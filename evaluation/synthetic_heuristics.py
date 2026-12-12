"""Run the paired synthetic heuristic study with separate validation and test seeds."""

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from itertools import product
from math import ceil
from pathlib import Path
from statistics import mean, median

from environment.datacenter import DataCenter
from environment.server import Server
from schedulers.edf import EarliestDeadlineFirstScheduler
from schedulers.greedy import GreedyLeastLoadedScheduler
from schedulers.round_robin import RoundRobinScheduler
from simulation.energy_model import EnergyModel
from simulation.job_generator import generate_jobs
from simulation.renewable_model import RenewableEnergyModel
from simulation.simulator import Simulation


SERVER_COUNT = 5
JOB_COUNT = 36
HORIZON = 240
VALIDATION_SEEDS = tuple(range(10, 15))
TEST_SEEDS = tuple(range(100, 110))
THRESHOLDS = (0.35, 0.50, 0.65, 0.80)
URGENCY_MARGINS = (6, 10, 14, 18)
ON_TIME_TOLERANCE = 0.02


@dataclass(frozen=True)
class Scenario:
    load: str
    arrival_interval: float
    deadlines: str
    deadline_offset: int
    profile: str
    renewable_fraction: float | None


SCENARIOS = tuple(
    Scenario(*load, *deadlines, *profile)
    for load, deadlines, profile in product(
        (("low", 4), ("high", 0.75)),
        (("tight", 0), ("relaxed", 20)),
        (("flat", 0.5), ("varying", None)),
    )
)


def workload(scenario, seed):
    return generate_jobs(
        JOB_COUNT, seed=seed, arrival_interval=scenario.arrival_interval,
        deadline_offset=scenario.deadline_offset,
    )


def simulate(scenario, jobs, scheduler):
    servers = [Server(server_id) for server_id in range(1, SERVER_COUNT + 1)]
    return Simulation(
        DataCenter(servers), scheduler, jobs,
        RenewableEnergyModel(constant_availability=scenario.renewable_fraction),
        EnergyModel(), horizon=HORIZON,
    ).run()


def grid_wh_per_completed_job(result):
    completed = result["completed_jobs"]
    return 1000 * result["grid_energy_kwh"] / completed if completed else None


def tune(*, exploratory=False):
    validation_scenarios = [scenario for scenario in SCENARIOS if scenario.profile == "varying"]
    validation_pairs = {}
    for scenario in validation_scenarios:
        validation_pairs[scenario] = []
        for seed in VALIDATION_SEEDS:
            jobs = workload(scenario, seed)
            immediate = simulate(scenario, jobs, EarliestDeadlineFirstScheduler())
            validation_pairs[scenario].append((jobs, immediate))

    trials = []
    for threshold, margin in product(THRESHOLDS, URGENCY_MARGINS):
        on_time_differences = []
        grid_differences = []
        deficit = deferrals = 0
        for scenario, pairs in validation_pairs.items():
            candidate_results = [
                simulate(scenario, jobs, EarliestDeadlineFirstScheduler(
                    renewable_threshold=threshold, urgency_margin=margin,
                ))
                for jobs, _ in pairs
            ]
            differences = []
            scenario_completion_delta = 0
            for (_, baseline), candidate in zip(pairs, candidate_results):
                differences.append(candidate["on_time_completion_rate"] - baseline["on_time_completion_rate"])
                scenario_completion_delta += candidate["completed_jobs"] - baseline["completed_jobs"]
                deferrals += candidate["deferral_steps"]
                candidate_grid = grid_wh_per_completed_job(candidate)
                baseline_grid = grid_wh_per_completed_job(baseline)
                if candidate_grid is not None and baseline_grid is not None:
                    grid_differences.append(candidate_grid - baseline_grid)
            on_time_differences.append(mean(differences))
            deficit += max(0, -scenario_completion_delta)

        worst_on_time_delta = min(on_time_differences)
        mean_grid_delta = mean(grid_differences) if grid_differences else None
        trials.append({
            "renewable_threshold": threshold,
            "urgency_margin": margin,
            "mean_grid_delta_wh_per_completed_job": mean_grid_delta,
            "worst_on_time_delta_pp": 100 * worst_on_time_delta,
            "completion_deficit": deficit,
            "deferral_steps": deferrals,
            "meets_validation_guard": (
                worst_on_time_delta >= -ON_TIME_TOLERANCE and deficit == 0
                and deferrals > 0 and mean_grid_delta is not None
            ),
        })

    viable = [row for row in trials if row["meets_validation_guard"]]
    if viable:
        winner = min(viable, key=lambda row: row["mean_grid_delta_wh_per_completed_job"])
    elif exploratory:
        active = [row for row in trials if row["deferral_steps"]]
        winner = min(active, key=lambda row: (
            row["completion_deficit"], -row["worst_on_time_delta_pp"],
            float("inf") if row["mean_grid_delta_wh_per_completed_job"] is None
            else row["mean_grid_delta_wh_per_completed_job"],
        ), default=None)
    else:
        winner = None
    if winner is None:
        winner = {
            "renewable_threshold": 0.0, "urgency_margin": 0, "mean_grid_delta_wh_per_completed_job": 0.0,
            "worst_on_time_delta_pp": 0.0, "completion_deficit": 0, "deferral_steps": 0,
            "meets_validation_guard": True,
        }
    return winner, trials


def result_metrics(result):
    delays = sorted(record["queue_delay"] for record in result["completion_records"])
    elapsed = result["simulation_time"]
    return {
        "offered_jobs": result["total_jobs"], "completed_jobs": result["completed_jobs"],
        "on_time_pct": 100 * result["on_time_completion_rate"],
        "late_completed_jobs": result["late_completed_jobs"],
        "deadline_violations": result["deadline_violations"],
        "unfinished_jobs": result["unfinished_jobs"], "rejected_jobs": result["rejected_jobs"],
        "grid_wh_per_completed_job": grid_wh_per_completed_job(result),
        "total_kwh": result["total_energy_kwh"], "grid_kwh": result["grid_energy_kwh"],
        "renewable_pct": 100 * result["renewable_utilization"],
        "median_queue_delay_s": median(delays) if delays else None,
        "p95_queue_delay_s": delays[ceil(0.95 * len(delays)) - 1] if delays else None,
        "throughput_jobs_per_s": result["completed_jobs"] / elapsed if elapsed else 0.0,
        "deferral_steps": result["deferral_steps"],
    }


def result_row(scenario, seed, scheduler_name, result):
    return {
        "load": scenario.load, "deadlines": scenario.deadlines, "profile": scenario.profile,
        "seed": seed, "scheduler": scheduler_name, **result_metrics(result),
    }


def demo_example(scenario, seed, results, settings):
    immediate = {record["job_id"]: record for record in results["edf"]["completion_records"]}
    delayed_on_time, late = [], []
    for record in results["renewable_edf"]["completion_records"]:
        job_id = record["job_id"]
        if record["deadline_violated"]:
            late.append(job_id)
        elif job_id in immediate and record["start_time"] > immediate[job_id]["start_time"]:
            delayed_on_time.append(job_id)

    return {
        "request": {
            "jobs": JOB_COUNT, "servers": SERVER_COUNT, "seed": seed, "horizon": HORIZON,
            "arrival_interval": scenario.arrival_interval,
            "deadline_offset": scenario.deadline_offset,
            "renewable_fraction": scenario.renewable_fraction,
            "renewable_threshold": settings["renewable_threshold"],
            "urgency_margin": settings["urgency_margin"],
        },
        "scenario": asdict(scenario),
        "delayed_on_time_job_ids": delayed_on_time,
        "late_job_ids": late,
        "completion_records": {
            name: results[name]["completion_records"] for name in ("edf", "renewable_edf")
        },
    }


def evaluate(settings):
    rows, summary = [], []
    demo = None
    demo_score = (False, False)
    for scenario in SCENARIOS:
        by_scheduler = {}
        for seed in TEST_SEEDS:
            jobs = workload(scenario, seed)
            schedulers = {
                "round_robin": RoundRobinScheduler(), "greedy": GreedyLeastLoadedScheduler(),
                "edf": EarliestDeadlineFirstScheduler(),
                "renewable_edf": EarliestDeadlineFirstScheduler(
                    renewable_threshold=settings["renewable_threshold"],
                    urgency_margin=settings["urgency_margin"],
                ),
            }
            results = {}
            for name, scheduler in schedulers.items():
                results[name] = simulate(scenario, jobs, scheduler)
                row = result_row(scenario, seed, name, results[name])
                rows.append(row)
                by_scheduler.setdefault(name, []).append(row)

            if scenario.profile == "varying" and results["renewable_edf"]["deferral_steps"]:
                candidate = demo_example(scenario, seed, results, settings)
                score = (bool(candidate["delayed_on_time_job_ids"]), bool(candidate["late_job_ids"]))
                if demo is None or score > demo_score:
                    demo, demo_score = candidate, score

        baseline_rows = by_scheduler["edf"]
        for name, scenario_rows in by_scheduler.items():
            first = scenario_rows[0]
            aggregated = {
                **{key: first[key] for key in ("load", "deadlines", "profile", "scheduler")},
                "runs": len(scenario_rows),
            }
            for metric in first:
                if metric in {"seed", "load", "deadlines", "profile", "scheduler"}:
                    continue
                values = [row[metric] for row in scenario_rows if row[metric] is not None]
                aggregated[f"mean_{metric}"] = mean(values) if values else None
            aggregated["on_time_delta_vs_edf_pp"] = mean(
                row["on_time_pct"] - baseline["on_time_pct"]
                for row, baseline in zip(scenario_rows, baseline_rows)
            )
            grid_deltas = [
                row["grid_wh_per_completed_job"] - baseline["grid_wh_per_completed_job"]
                for row, baseline in zip(scenario_rows, baseline_rows)
                if row["grid_wh_per_completed_job"] is not None
                and baseline["grid_wh_per_completed_job"] is not None
            ]
            aggregated["grid_delta_vs_edf_wh_per_completed_job"] = mean(grid_deltas) if grid_deltas else None
            summary.append(aggregated)
    return rows, summary, demo


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("results/synthetic_heuristics"))
    parser.add_argument("--exploratory-rule", action="store_true", help="Allow selection of a rule that failed validation")
    args = parser.parse_args()
    output = args.output
    output.mkdir(parents=True, exist_ok=True)

    settings, trials = tune(exploratory=args.exploratory_rule)
    rows, summary, demo = evaluate(settings)
    write_csv(output / "validation.csv", trials)
    write_csv(output / "runs.csv", rows)
    write_csv(output / "summary.csv", summary)
    study = {
        "servers": SERVER_COUNT, "jobs": JOB_COUNT, "horizon": HORIZON,
        "validation_seeds": VALIDATION_SEEDS, "test_seeds": TEST_SEEDS,
        "scenarios": [asdict(scenario) for scenario in SCENARIOS],
        "validation_on_time_tolerance_pp": 100 * ON_TIME_TOLERANCE,
        "selected_rule": settings,
    }
    (output / "study.json").write_text(json.dumps(study, indent=2) + "\n", encoding="utf-8")
    if demo is not None:
        (output / "demo_case.json").write_text(json.dumps(demo, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(rows)} held-out runs and {len(summary)} summaries to {output}")
    print(f"Selected renewable threshold {settings['renewable_threshold']:.0%} with "
          f"a {settings['urgency_margin']} s urgency margin. "
          f"Validation guard met: {settings['meets_validation_guard']}.")


if __name__ == "__main__":
    main()
