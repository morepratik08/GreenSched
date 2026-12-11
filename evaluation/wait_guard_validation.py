"""Compare frozen PPO checkpoints with the optional wait guard on validation cases."""

import argparse
import json
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path

from evaluation.ppo_evaluation import evaluation_row, evaluate_heuristic, evaluate_timing
from evaluation.ppo_evaluation import file_sha256, load_frozen_ppo_models, paired_cases, summarize
from evaluation.synthetic_heuristics import ON_TIME_TOLERANCE, VALIDATION_SEEDS, write_csv
from schedulers.dispatch_guard import DispatchGuard
from schedulers.edf import EarliestDeadlineFirstScheduler
from simulation.trace_workload import TraceWorkload


GUARD = DispatchGuard(urgency_margin_s=18, max_queue_age_s=10)
OVERRIDE_FIELDS = ("guard_overrides", "guard_deadline_overrides", "guard_queue_age_overrides")


def validation_cases(trace):
    if trace.split != "validation":
        raise ValueError("The wait guard study requires the Borg validation window")
    yield from paired_cases(trace, VALIDATION_SEEDS)


def evaluate_guard(cases, models, settings):
    rows = []
    for case in cases:
        outcomes = {
            "edf": evaluate_heuristic(case, EarliestDeadlineFirstScheduler()),
            "renewable_edf": evaluate_heuristic(case, EarliestDeadlineFirstScheduler(
                renewable_threshold=settings["renewable_threshold"], urgency_margin=settings["urgency_margin"],
            )),
            "guard_only": evaluate_timing(case, None, dispatch_guard=GUARD),
        }
        for seed, model in models.items():
            outcomes[f"ppo_{seed}"] = evaluate_timing(case, model)
            outcomes[f"guarded_ppo_{seed}"] = evaluate_timing(case, model, dispatch_guard=GUARD)

        for policy, result in outcomes.items():
            rows.append(evaluation_row(case, policy, result) | {
                field: result.get(field, 0) for field in OVERRIDE_FIELDS
            })
    return rows


def summarize_guard(rows):
    counts = defaultdict(Counter)
    for row in rows:
        for scenario in (row["scenario"], "all"):
            group = counts[row["dataset"], scenario, row["policy"]]
            group.update({field: row[field] for field in OVERRIDE_FIELDS})
    return [
        row | {field: counts[row["dataset"], row["scenario"], row["policy"]][field] for field in OVERRIDE_FIELDS}
        for row in summarize(rows)
    ]


def service_screen(summary):
    """Check completion and on-time service per scenario against matched EDF."""
    edf_completed = {(row["dataset"], row["scenario"]): row["completed_jobs"]
                     for row in summary if row["policy"] == "edf"}
    scenarios = defaultdict(list)
    for row in summary:
        if row["scenario"] != "all":
            scenarios[row["policy"]].append(row)

    rows = []
    for policy, cases in scenarios.items():
        below_target = [
            f"{row['dataset']}/{row['scenario']}" for row in cases
            if row["on_time_delta_vs_edf_pp"] < -100 * ON_TIME_TOLERANCE - 1e-9
            or row["completed_jobs"] < edf_completed[row["dataset"], row["scenario"]]
        ]
        rows.append({
            "policy": policy,
            "passes_service_screen": not below_target,
            "scenarios_below_target": "; ".join(below_target),
            "worst_on_time_delta_vs_edf_pp": min(row["on_time_delta_vs_edf_pp"] for row in cases),
            "zero_completion_runs": sum(row["zero_completion_runs"] for row in cases),
        })
    return rows


def write_report(output, summary, screened):
    lines = [
        "# GreenSched dispatch guard validation", "",
        "The guard dispatches a feasible EDF candidate when it has 18 seconds or less until its deadline "
        "or has been in the queue for at least 10 seconds. Guard-only requests wait until an override. "
        "Guarded PPO uses the original checkpoints, with a rule that overrides some wait decisions.", "",
        "The study uses 40 synthetic validation cases and 10 replays of a single Borg validation window. "
        "Each policy shares the same workload and horizon. The service screen checks for at least as many "
        "completions as immediate EDF and at most a two-percentage-point drop in on-time completion in each "
        "scenario. Pooled grid Wh per job includes electricity from zero-completion runs in its numerator.", "",
        "| Workload | Policy | Completed / offered | On time | Pooled grid Wh / completed | Overrides |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for row in summary:
        if row["scenario"] == "all":
            amount = row["pooled_grid_wh_per_completed_job"]
            energy = f"{amount:.3f}" if amount is not None else "Undefined"
            lines.append(f"| {row['dataset']} | {row['policy']} | {row['completed_jobs']}/{row['offered_jobs']} "
                         f"| {row['on_time_pct']:.1f}% | {energy} | {row['guard_overrides']} |")
    passed = [row["policy"] for row in screened if row["passes_service_screen"]]
    lines.extend([
        "", "Policies that met the service screen across all scenarios were " + ", ".join(passed) + ".", "",
        "[Per-case runs](runs.csv) · [Scenario summaries](summary.csv) · [Service screen](service_screen.csv) "
        "· [Settings and model fingerprints](study.json)",
    ])
    (output / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ppo-root", type=Path, default=Path("results/ppo"))
    parser.add_argument("--borg-validation", type=Path, default=Path("results/borg_workloads/validation.json"))
    parser.add_argument("--heuristic-study", type=Path, default=Path("results/synthetic_heuristics/study.json"))
    parser.add_argument("--output", type=Path, default=Path("results/wait_guard_validation"))
    args = parser.parse_args()

    import torch

    torch.set_num_threads(1)
    heuristic_study = json.loads(args.heuristic_study.read_text(encoding="utf-8"))
    if tuple(heuristic_study["validation_seeds"]) != VALIDATION_SEEDS:
        raise ValueError("The frozen heuristic study and guard validation seeds do not match")
    settings = heuristic_study["selected_rule"]
    cases = tuple(validation_cases(TraceWorkload.load(args.borg_validation)))
    models, fingerprints = load_frozen_ppo_models(args.ppo_root)

    print(f"Evaluating {len(cases)} validation cases on CPU", flush=True)
    rows = evaluate_guard(cases, models, settings)
    summary = summarize_guard(rows)
    screened = service_screen(summary)
    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output / "runs.csv", rows)
    write_csv(args.output / "summary.csv", summary)
    write_csv(args.output / "service_screen.csv", screened)
    write_report(args.output, summary, screened)
    (args.output / "study.json").write_text(json.dumps({
        "split": "validation", "case_seeds": VALIDATION_SEEDS,
        "guard": asdict(GUARD), "renewable_edf": settings, "models": fingerprints,
        "borg_validation_sha256": file_sha256(args.borg_validation),
        "matched_cases": len(cases), "policy_runs": len(rows),
    }, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(rows)} policy runs to {args.output}", flush=True)


if __name__ == "__main__":
    main()
