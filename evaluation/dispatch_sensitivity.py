"""Evaluate current dispatch policies under paired renewable and workload conditions."""

import argparse
import json
import random
from collections import defaultdict
from pathlib import Path

from environment.datacenter import DataCenter
from environment.runtime_model import HardwareProfile, RuntimeModel
from environment.server import Server
from evaluation.confirmation import code_fingerprints, save_json
from evaluation.ppo_evaluation import file_sha256
from evaluation.synthetic_heuristics import HORIZON, JOB_COUNT, SCENARIOS, SERVER_COUNT, write_csv
from schedulers.edf import EarliestDeadlineFirstScheduler
from schedulers.greedy import GreedyLeastLoadedScheduler
from simulation.energy_model import EnergyModel
from simulation.job_generator import generate_jobs
from simulation.renewable_model import RenewableEnergyModel
from simulation.simulator import Simulation
from simulation.trace_workload import TraceWorkload


def profiles(recorded):
    yield "flat_low", RenewableEnergyModel(0.2)
    yield "flat_mid", RenewableEnergyModel(0.5)
    for phase in range(0, 60, 10):
        yield f"varying_{phase}s", RenewableEnergyModel(phase=phase)
    if recorded:
        yield "supplied_series", RenewableEnergyModel(profile=recorded)


def cases(seeds, traces, hardware, recorded):
    configurations = [scenario for scenario in SCENARIOS if scenario.profile == "varying"]
    for seed in seeds:
        for config in configurations:
            jobs = generate_jobs(JOB_COUNT, seed, arrival_interval=config.arrival_interval,
                                 deadline_offset=config.deadline_offset, hardware_runtime=hardware)
            for label, renewable in profiles(recorded):
                yield "synthetic", f"{config.load}_{config.deadlines}", seed, label, jobs, HORIZON, renewable
        for name, trace in traces:
            jobs = trace.replay_jobs(seed=seed)
            for label, renewable in profiles(recorded):
                yield name, "trace", seed, label, jobs, trace.evaluation_horizon(), renewable


def evaluate(dataset, demand, seed, profile, jobs, horizon, renewable, *, hardware, slo):
    schedulers = {
        "single_edf": (EarliestDeadlineFirstScheduler(), False, False),
        "parallel_edf": (EarliestDeadlineFirstScheduler(), True, True),
        "parallel_greedy": (GreedyLeastLoadedScheduler(), True, False),
        "parallel_renewable_edf": (EarliestDeadlineFirstScheduler(renewable_threshold=0.35, urgency_margin=18), True, True),
    }
    if hardware:
        schedulers["parallel_renewable_blind"] = (
            EarliestDeadlineFirstScheduler(renewable_threshold=0.35, urgency_margin=18), True, False,
        )
    for name, (scheduler, parallel, estimates) in schedulers.items():
        model = RuntimeModel(HardwareProfile()) if hardware else None
        servers = [Server(i + 1) for i in range(SERVER_COUNT)]
        result = Simulation(
            DataCenter(servers, runtime_model=model), scheduler, jobs, renewable, EnergyModel(),
            horizon=horizon, parallel_dispatch=parallel, scheduler_uses_estimates=estimates,
        ).run()
        yield {
            "dataset": dataset, "demand": demand, "case_seed": seed, "profile": profile, "policy": name,
            "requested_jobs": result["requested_jobs"], "completed_jobs": result["completed_jobs"],
            "on_time_jobs": result["on_time_jobs"], "on_time_rate": result["requested_on_time_rate"],
            "meets_absolute_slo": result["requested_on_time_rate"] >= slo,
            "unresolved_jobs": result["unresolved_jobs"], "rejected_jobs": result["rejected_jobs"],
            "p95_observed_queue_delay_s": result["p95_observed_queue_delay_s"],
            "censored_queue_delays": result["censored_queue_delays"],
            "grid_wh": 1000 * result["grid_energy_kwh"], "active_grid_wh": 1000 * result["active_grid_energy_kwh"],
        }


def paired_summary(rows):
    references = {(r["dataset"], r["demand"], r["case_seed"], r["profile"]): r
                  for r in rows if r["policy"] == "parallel_edf"}
    groups = defaultdict(lambda: defaultdict(list))
    for row in rows:
        group = row["dataset"], row["demand"], row["profile"], row["policy"]
        key = row["dataset"], row["demand"], row["case_seed"], row["profile"]
        reference = references[key]
        groups[group][row["case_seed"]].append((row, reference))
    result = []
    for (dataset, demand, profile, policy), blocks in sorted(groups.items()):
        pairs = [pair for block in blocks.values() for pair in block]
        worst = min(row["on_time_rate"] - reference["on_time_rate"] for row, reference in pairs)
        left = sum(row["completed_jobs"] for row, _ in pairs)
        right = sum(reference["completed_jobs"] for _, reference in pairs)
        grid = sum(row["grid_wh"] for row, _ in pairs) / left if left else None
        ref_grid = sum(reference["grid_wh"] for _, reference in pairs) / right if right else None
        trials = []
        if dataset == "synthetic" and len(blocks) >= 2:
            rng = random.Random(42)
            block_deltas = [sum(row["on_time_rate"] - ref["on_time_rate"] for row, ref in block) / len(block)
                            for block in blocks.values()]
            trials = sorted(100 * sum(rng.choices(block_deltas, k=len(blocks))) / len(blocks) for _ in range(1000))
        result.append({
            "dataset": dataset, "demand": demand, "profile": profile, "policy": policy, "cases": len(pairs),
            "worst_case_on_time_delta_pp": 100 * worst,
            "mean_on_time_delta_pp": 100 * sum(row["on_time_rate"] - ref["on_time_rate"]
                                               for row, ref in pairs) / len(pairs),
            "paired_ci_low_pp": trials[25] if trials else None, "paired_ci_high_pp": trials[974] if trials else None,
            "absolute_slo_cases": sum(row["meets_absolute_slo"] for row, _ in pairs),
            "completion_deficit_cases": sum(row["completed_jobs"] < ref["completed_jobs"] for row, ref in pairs),
            "unresolved_jobs": sum(row["unresolved_jobs"] for row, _ in pairs),
            "grid_wh_per_completion": grid,
            "grid_delta_pct": 100 * (grid / ref_grid - 1) if grid is not None and ref_grid else None,
        })
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seeds", type=int, nargs="+", default=list(range(300, 310)))
    parser.add_argument("--slo", type=float, default=0.95)
    parser.add_argument("--hardware", action="store_true", help="Run the synthetic hardware sensitivity study")
    parser.add_argument("--borg", type=Path, action="append", default=[], help="Independent prepared replay window")
    parser.add_argument("--renewable-series", type=Path, help="JSON array of one-second renewable fractions")
    args = parser.parse_args()
    if len(set(args.seeds)) != len(args.seeds) or not 0 <= args.slo <= 1:
        parser.error("Seeds must be unique and the absolute service target must be between zero and one")
    if args.hardware and args.borg:
        parser.error("Trace model calibration requires hardware throughput data")
    traces = [(path.stem, TraceWorkload.load(path)) for path in args.borg]
    if len(set(name for name, _ in traces) | {"synthetic"}) != len(traces) + 1:
        parser.error("Trace filenames must identify distinct windows")
    collections = set()
    for _, trace in traces:
        identities = {task.collection_id for task in trace.tasks}
        if trace.split == "train" or not identities or identities & collections:
            parser.error("Supply nonempty, disjoint evaluation windows with no shared collections")
        collections.update(identities)
    recorded = json.loads(args.renewable_series.read_bytes()) if args.renewable_series else None
    if args.renewable_series and (
        not isinstance(recorded, list) or len(recorded) < max([HORIZON, *(t.evaluation_horizon() for _, t in traces)])
    ):
        parser.error("The renewable series must cover each case's full horizon with one sample per second")
    args.output.mkdir(parents=True, exist_ok=True)
    if any(args.output.iterdir()):
        parser.error("Choose an empty output directory for each study")
    rows = [row for case in cases(args.seeds, traces, args.hardware, recorded)
            for row in evaluate(*case, hardware=args.hardware, slo=args.slo)]
    write_csv(args.output / "runs.csv", rows)
    write_csv(args.output / "paired_summary.csv", paired_summary(rows))
    save_json(args.output / "study.json", {
        "seeds": args.seeds, "hardware": args.hardware, "absolute_slo": args.slo, "runs": len(rows),
        "traces": {str(path): file_sha256(path) for path in args.borg},
        "renewable_series_sha256": file_sha256(args.renewable_series) if args.renewable_series else None,
        "code_sha256": code_fingerprints() | {"evaluation/dispatch_sensitivity.py": file_sha256(Path(__file__))},
    })
    print(f"Wrote {len(rows)} matched runs to {args.output}")


if __name__ == "__main__":
    main()
