"""Compare frozen heuristic policies and all three PPO seeds on paired test cases."""

import argparse
import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass
from math import ceil, isclose
from pathlib import Path
from statistics import mean

from environment.datacenter import DataCenter
from environment.job import Job
from environment.server import Server
from evaluation.synthetic_heuristics import HORIZON, SCENARIOS, SERVER_COUNT, TEST_SEEDS
from evaluation.synthetic_heuristics import result_metrics, workload, write_csv
from rl.datacenter_env import GreenSchedEnv
from schedulers.edf import EarliestDeadlineFirstScheduler
from schedulers.greedy import GreedyLeastLoadedScheduler
from schedulers.round_robin import RoundRobinScheduler
from simulation.energy_model import EnergyModel
from simulation.renewable_model import RenewableEnergyModel
from simulation.simulator import Simulation
from simulation.trace_workload import TraceWorkload


MODEL_SEEDS = (42, 43, 44)
HEURISTIC_NAMES = ("round_robin", "greedy", "edf", "renewable_edf")
POLICY_LABELS = {
    "round_robin": "Round Robin", "greedy": "Greedy", "edf": "EDF",
    "renewable_edf": "Renewable EDF", **{f"ppo_{seed}": f"PPO {seed}" for seed in MODEL_SEEDS},
}


@dataclass(frozen=True)
class TestCase:
    dataset: str
    scenario: str
    profile: str
    seed: int
    jobs: tuple[Job, ...]
    horizon: int
    renewable_fraction: float | None
    renewable_phase: float = 0
    renewable_profile: tuple[float, ...] | None = None

    def renewable_model(self):
        return RenewableEnergyModel(self.renewable_fraction, phase=self.renewable_phase,
                                    profile=self.renewable_profile)


def paired_cases(trace, seeds):
    for scenario in SCENARIOS:
        for seed in seeds:
            yield TestCase(
                "synthetic", f"{scenario.load}_{scenario.deadlines}_{scenario.profile}",
                scenario.profile, seed, tuple(workload(scenario, seed)), HORIZON, scenario.renewable_fraction,
            )
    for seed in seeds:
        jobs = tuple(trace.replay_jobs(seed=seed))
        for profile, renewable_fraction in (("flat", 0.5), ("varying", None)):
            yield TestCase("borg", profile, profile, seed, jobs, trace.evaluation_horizon(), renewable_fraction)


def held_out_cases(trace):
    if trace.split != "test":
        raise ValueError("The evaluation requires the held-out Borg test window")
    yield from paired_cases(trace, TEST_SEEDS)


def evaluate_heuristic(case, scheduler):
    servers = [Server(index) for index in range(1, SERVER_COUNT + 1)]
    return Simulation(
        DataCenter(servers), scheduler, case.jobs, case.renewable_model(), EnergyModel(),
        horizon=case.horizon,
    ).run()


def evaluate_timing(case, model, *, dispatch_guard=None, queue_features=False, context_features=False,
                    runtime_model=None, check_budget=None):
    if model is None and dispatch_guard is None:
        raise ValueError("The guard-only policy requires a dispatch guard")
    env = GreenSchedEnv(
        num_servers=SERVER_COUNT, edf_timing=True, horizon=case.horizon,
        renewable_model=case.renewable_model(), dispatch_guard=dispatch_guard,
        queue_features=queue_features, context_features=context_features,
    )
    try:
        observation, _ = env.reset(options={"jobs": case.jobs, "runtime_model": runtime_model})
        if model is not None and (model.action_space != env.action_space or model.observation_space != env.observation_space):
            raise ValueError("Checkpoint is incompatible with the EDF timing environment")
        for _ in range(ceil(case.horizon)):
            if check_budget is not None:
                check_budget()
            # Without a feasible job, both timing actions advance the same simulator state.
            action = (env.wait_action if model is None or env.dispatch_request is None
                      else model.predict(observation, deterministic=True)[0])
            observation, _, terminated, truncated, info = env.step(action)
            if terminated or truncated:
                return info["episode_results"]
        raise RuntimeError(f"Timing policy failed to reach the agreed horizon for {case.scenario}")
    finally:
        env.close()


def evaluation_row(case, policy, result):
    if result["total_jobs"] != len(case.jobs) or result["simulation_time"] != case.horizon:
        raise ValueError(f"{policy} did not use the common workload horizon for {case.scenario}")
    return {
        "dataset": case.dataset, "scenario": case.scenario, "renewable_profile": case.profile,
        "case_seed": case.seed, "policy": policy, "horizon_s": case.horizon,
        "on_time_jobs": result["on_time_jobs"], **result_metrics(result),
    }


def run_benchmark(cases, models, settings):
    rows = []
    for case in cases:
        heuristics = (
            RoundRobinScheduler(), GreedyLeastLoadedScheduler(), EarliestDeadlineFirstScheduler(),
            EarliestDeadlineFirstScheduler(renewable_threshold=settings["renewable_threshold"],
                                           urgency_margin=settings["urgency_margin"]),
        )
        results = {
            name: evaluate_heuristic(case, heuristic) for name, heuristic in zip(HEURISTIC_NAMES, heuristics)
        }
        results.update((f"ppo_{seed}", evaluate_timing(case, model)) for seed, model in models.items())
        rows.extend(evaluation_row(case, policy, result) for policy, result in results.items())
    return rows


def case_key(row):
    return row["dataset"], row["scenario"], row["case_seed"]


def pooled_grid_wh(rows):
    completed = sum(row["completed_jobs"] for row in rows)
    return 1000 * sum(row["grid_kwh"] for row in rows) / completed if completed else None


def summarize(rows):
    edf = {case_key(row): row for row in rows if row["policy"] == "edf"}
    groups = defaultdict(list)
    for row in rows:
        groups[row["dataset"], row["scenario"], row["policy"]].append(row)
        groups[row["dataset"], "all", row["policy"]].append(row)

    result = []
    for (dataset, scenario, policy), runs in groups.items():
        baseline = [edf[case_key(run)] for run in runs]
        offered = sum(row["offered_jobs"] for row in runs)
        complete = sum(row["completed_jobs"] for row in runs)
        on_time = sum(row["on_time_jobs"] for row in runs)
        pooled, edf_pooled = pooled_grid_wh(runs), pooled_grid_wh(baseline)
        delays = [row["median_queue_delay_s"] for row in runs if row["median_queue_delay_s"] is not None]
        joint_wins = sum(
            row["completed_jobs"] >= ref["completed_jobs"] and row["on_time_jobs"] >= ref["on_time_jobs"]
            and row["grid_wh_per_completed_job"] is not None and ref["grid_wh_per_completed_job"] is not None
            and row["grid_wh_per_completed_job"] < ref["grid_wh_per_completed_job"]
            and not isclose(row["grid_wh_per_completed_job"], ref["grid_wh_per_completed_job"], abs_tol=1e-9)
            for row, ref in zip(runs, baseline, strict=True)
        )
        result.append({
            "dataset": dataset, "scenario": scenario, "policy": policy,
            "paired_cases": len(runs), "offered_jobs": offered, "completed_jobs": complete,
            "on_time_jobs": on_time, "on_time_pct": 100 * on_time / offered,
            "late_completed_jobs": sum(row["late_completed_jobs"] for row in runs),
            "unfinished_jobs": sum(row["unfinished_jobs"] for row in runs),
            "rejected_jobs": sum(row["rejected_jobs"] for row in runs),
            "zero_completion_runs": sum(row["completed_jobs"] == 0 for row in runs),
            "mean_grid_kwh_per_run": mean(row["grid_kwh"] for row in runs),
            "mean_total_kwh_per_run": mean(row["total_kwh"] for row in runs),
            "pooled_grid_wh_per_completed_job": pooled,
            "pooled_grid_delta_vs_edf_pct": 100 * (pooled / edf_pooled - 1)
            if pooled is not None and edf_pooled else None,
            "on_time_delta_vs_edf_pp": 100 * (on_time - sum(row["on_time_jobs"] for row in baseline)) / offered,
            "mean_run_median_queue_delay_s": mean(delays) if delays else None,
            "mean_deferral_steps": mean(row["deferral_steps"] for row in runs),
            "paired_grid_service_wins_vs_edf": joint_wins,
        })
    return result


def write_report(output, summary):
    lines = [
        "# GreenSched held-out evaluation", "",
        "The 80 synthetic cases cover eight settings with ten workload seeds each. The 20 Borg cases replay "
        "one held-out 82-task window with ten seeded deadline assignments and two renewable profiles. "
        "The Borg cases share one observed arrival sequence, so they provide a sensitivity study for that window.",
        "",
        "Every PPO model was evaluated with deterministic actions and the same EDF job selection and "
        "least-loaded placement as the two EDF baselines. Renewable EDF used its frozen validation settings.",
        "",
        "Pooled grid Wh per completed job divides total grid Wh from all runs by all completed jobs. "
        "Energy from zero-completion runs remains in the numerator. Their individual ratios are undefined. "
        "The on-time denominator includes every offered job. The trade-off plot uses a zoomed energy scale for Borg.",
        "",
        "## Aggregate results", "",
        "| Workload | Policy | Completed / offered | On time | Grid Wh / completed job | Zero-completion runs |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for row in summary:
        if row["scenario"] != "all":
            continue
        dataset = "Synthetic" if row["dataset"] == "synthetic" else "Borg"
        value = row["pooled_grid_wh_per_completed_job"]
        grid = f"{value:.3f}" if value is not None else "Undefined"
        lines.append(
            f"| {dataset} | {POLICY_LABELS[row['policy']]} | {row['completed_jobs']:,} / {row['offered_jobs']:,} "
            f"| {row['on_time_pct']:.1f}% | {grid} | {row['zero_completion_runs']} |"
        )
    lines.extend([
        "", "## Artifacts", "",
        "- [Per-case data](runs.csv) and [scenario summaries](summary.csv)",
        "- [Energy and deadline trade-off](energy_service_tradeoff.png) and [job outcomes](completion_outcomes.png)",
        "- [Frozen inputs and model fingerprints](study.json)",
    ])
    (output / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def plot_outcomes(output, summary):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    datasets = ("synthetic", "borg")
    pooled = {dataset: [row for row in summary if row["dataset"] == dataset and row["scenario"] == "all"]
              for dataset in datasets}
    titles = {"synthetic": "Synthetic test scenarios", "borg": "Borg test window"}
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), layout="constrained")
    for dataset, axis in zip(datasets, axes, strict=True):
        finite_points = defaultdict(list)
        undefined = []
        for row in pooled[dataset]:
            grid = row["pooled_grid_wh_per_completed_job"]
            label = POLICY_LABELS[row["policy"]]
            if grid is None:
                undefined.append(label)
            else:
                finite_points[round(grid, 8), round(row["on_time_pct"], 6)].append(label)
        grid_values = [point[0] for point in finite_points]
        grid_span = max(grid_values) - min(grid_values) if len(grid_values) > 1 else 0.01
        label_y = 105.0
        for (grid, on_time), labels in sorted(finite_points.items(), key=lambda item: -item[0][1]):
            axis.scatter(grid, on_time, color="#236181", s=42, zorder=3)
            label_y = max(5.0, min(label_y - 6.5, on_time - 1))
            axis.annotate(
                " / ".join(labels), (grid, on_time), xytext=(grid + 0.055 * grid_span, label_y),
                fontsize=8, va="center", arrowprops={"arrowstyle": "-", "color": "#557580", "lw": 0.7},
            )
        title = titles[dataset] if dataset == "synthetic" else "Borg test window, zoomed energy scale"
        axis.set(title=title, xlabel="Pooled grid Wh per completed job", ylabel="Jobs finished on time (%)",
                 ylim=(0, 104))
        axis.margins(x=0.35)
        axis.grid(alpha=0.25)
        if undefined:
            axis.text(0.03, 0.04, "Zero completions: " + ", ".join(undefined), transform=axis.transAxes, fontsize=9)
    fig.savefig(output / "energy_service_tradeoff.png", dpi=170)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), sharex=True, layout="constrained")
    outcomes = (("on_time_jobs", "On time", "#27867b"), ("late_completed_jobs", "Late", "#d6922a"),
                ("unfinished_jobs", "Unfinished", "#a84653"), ("rejected_jobs", "Rejected", "#888e94"))
    for dataset, axis in zip(datasets, axes, strict=True):
        rows = pooled[dataset]
        labels = [POLICY_LABELS[row["policy"]] for row in rows]
        previous = [0.0] * len(rows)
        for key, label, color in outcomes:
            values = [100 * row[key] / row["offered_jobs"] for row in rows]
            axis.barh(labels, values, left=previous, color=color, label=label)
            previous = [start + width for start, width in zip(previous, values, strict=True)]
        axis.set(title=titles[dataset], xlabel="Share of offered jobs (%)", xlim=(0, 100))
        axis.invert_yaxis()
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside lower center", ncol=4, frameon=False)
    fig.savefig(output / "completion_outcomes.png", dpi=170)
    plt.close(fig)


def file_sha256(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def load_frozen_ppo_models(root):
    from stable_baselines3 import PPO

    models, fingerprints = {}, []
    for seed in MODEL_SEEDS:
        run = root / f"edf_timing_seed_{seed}"
        metadata = json.loads((run / "run.json").read_text(encoding="utf-8"))
        if metadata["seed"] != seed or metadata["decision_mode"] != "edf_timing" or metadata["trace"]["split"] != "train":
            raise ValueError(f"Training metadata is inconsistent for seed {seed}")
        checkpoint = run / "model.zip"
        model = PPO.load(checkpoint, device="cpu")
        if model.num_timesteps != metadata["total_model_steps"]:
            raise ValueError(f"Checkpoint does not match the final recorded run for seed {seed}")
        models[seed] = model
        fingerprints.append({"seed": seed, "path": checkpoint.as_posix(), "sha256": file_sha256(checkpoint),
                             "trained_steps": model.num_timesteps})
    return models, fingerprints


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ppo-root", type=Path, default=Path("results/ppo"))
    parser.add_argument("--borg-test", type=Path, default=Path("results/borg_workloads/test.json"))
    parser.add_argument("--heuristic-study", type=Path, default=Path("results/synthetic_heuristics/study.json"))
    parser.add_argument("--output", type=Path, default=Path("results/held_out_evaluation"))
    args = parser.parse_args()

    import torch

    torch.set_num_threads(1)
    heuristic_study = json.loads(args.heuristic_study.read_text(encoding="utf-8"))
    if tuple(heuristic_study["test_seeds"]) != TEST_SEEDS:
        raise ValueError("The frozen heuristic study and evaluation seeds do not match")
    settings = heuristic_study["selected_rule"]
    trace = TraceWorkload.load(args.borg_test)
    cases = tuple(held_out_cases(trace))
    models, fingerprints = load_frozen_ppo_models(args.ppo_root)

    print(f"Evaluating {len(cases)} paired cases with {len(HEURISTIC_NAMES) + len(models)} policies on CPU", flush=True)
    rows = run_benchmark(cases, models, settings)
    summary = summarize(rows)
    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output / "runs.csv", rows)
    write_csv(args.output / "summary.csv", summary)
    write_report(args.output, summary)
    plot_outcomes(args.output, summary)
    study = {
        "models": fingerprints, "deterministic_ppo": True, "servers": SERVER_COUNT,
        "synthetic_workload_seeds": TEST_SEEDS, "borg_deadline_assignment_seeds": TEST_SEEDS,
        "borg_test": {"path": args.borg_test.as_posix(), "sha256": file_sha256(args.borg_test),
                      "tasks": len(trace.tasks), "observed_windows": 1},
        "renewable_edf": settings,
        "heuristic_study_sha256": file_sha256(args.heuristic_study),
        "paired_cases": len(cases), "policy_runs": len(rows),
    }
    (args.output / "study.json").write_text(json.dumps(study, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(rows)} runs and {len(summary)} summaries to {args.output}", flush=True)


if __name__ == "__main__":
    main()
