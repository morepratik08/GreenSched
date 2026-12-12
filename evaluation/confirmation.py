"""Confirm frozen Phase 5B policies on fresh paired cases and resume by evaluation seed."""

import argparse
import csv
import hashlib
import io
import json
import platform
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path
from tempfile import NamedTemporaryFile

from evaluation.borg_workloads import SHARD_CHECKSUMS, WINDOWS, Window, build_workloads, get_shards, read_windows
from evaluation.model_improvement import compare_families, evaluate_models, load_models
from evaluation.ppo_evaluation import case_key, evaluate_heuristic, evaluate_timing, evaluation_row, file_sha256, paired_cases
from evaluation.synthetic_heuristics import ON_TIME_TOLERANCE, SERVER_COUNT
from evaluation.wait_guard_validation import GUARD, OVERRIDE_FIELDS, service_screen, summarize_guard
from schedulers.edf import EarliestDeadlineFirstScheduler
from simulation.trace_workload import MICROSECONDS_PER_SECOND


SEEDS = tuple(range(200, 210))
BORG_WINDOW = Window("confirmation", *(seconds * MICROSECONDS_PER_SECOND for seconds in (18000, 18900, 20600)))
REFERENCES = ("edf", "renewable_edf", "guard_only")


def atomic_text(path, content):
    temp = NamedTemporaryFile(dir=path.parent, prefix=path.name, suffix=".tmp", delete=False)
    partial = Path(temp.name)
    try:
        with temp:
            temp.write(content.encode("utf-8"))
        partial.replace(path)
    finally:
        partial.unlink(missing_ok=True)


def save_json(path, value):
    atomic_text(path, json.dumps(value, indent=2) + "\n")


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def code_fingerprints():
    root = Path(__file__).resolve().parents[1]
    paths = [root / module for module in (
        "evaluation/borg_workloads.py", "evaluation/confirmation.py", "evaluation/model_improvement.py",
        "evaluation/ppo_evaluation.py", "evaluation/synthetic_heuristics.py",
        "evaluation/wait_guard_validation.py", "rl/datacenter_env.py",
    )]
    for directory in ("environment", "schedulers", "simulation"):
        paths.extend(sorted((root / directory).glob("*.py")))
    return {path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for path in paths}


def rows_digest(rows):
    return hashlib.sha256(json.dumps(rows, sort_keys=True, allow_nan=False).encode("utf-8")).hexdigest()


def save_csv(path, rows):
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
    atomic_text(path, output.getvalue())


def evaluate_seed(cases, models, settings):
    rows = []
    for case in cases:
        outcomes = (
            evaluate_heuristic(case, EarliestDeadlineFirstScheduler()),
            evaluate_heuristic(case, EarliestDeadlineFirstScheduler(
                renewable_threshold=settings["renewable_threshold"], urgency_margin=settings["urgency_margin"],
            )),
            evaluate_timing(case, None, dispatch_guard=GUARD),
        )
        for label, result in zip(REFERENCES, outcomes, strict=True):
            rows.append(evaluation_row(case, label, result) | {
                field: result.get(field, 0) for field in OVERRIDE_FIELDS
            })
    return rows + list(evaluate_models(cases, models))


def check_seed(rows, cases, policies):
    expected = {
        ((case.dataset, case.scenario, case.seed), policy, case.horizon, len(case.jobs))
        for case in cases for policy in policies
    }
    actual = {(case_key(row), row["policy"], row["horizon_s"], row["offered_jobs"]) for row in rows}
    if len(rows) != len(expected) or actual != expected:
        raise ValueError(f"Invalid policy runs for confirmation seed {cases[0].seed}")
    for row in rows:
        if (not 0 <= row["on_time_jobs"] <= row["completed_jobs"] <= row["offered_jobs"]
                or row["completed_jobs"] + row["rejected_jobs"] + row["unfinished_jobs"] != row["offered_jobs"]
                or not 0 <= row["grid_kwh"] <= row["total_kwh"]):
            raise ValueError(f"Invalid run totals for confirmation seed {cases[0].seed}")


def write_results(output, rows, fingerprints, trace):
    summary = summarize_guard(rows)
    screened = service_screen(summary)
    families = compare_families(summary, screened, fingerprints)
    passed = {row["policy"] for row in screened if row["passes_service_screen"]}
    tables = {"runs.csv": rows, "summary.csv": summary, "service_screen.csv": screened, "family_summary.csv": families}
    for filename, values in tables.items():
        save_csv(output / filename, values)

    lines = [
        "# GreenSched Phase 5C confirmation", "",
        f"The CPU benchmark completed {len(rows):,} paired policy runs. It used eight synthetic scenarios "
        f"and two renewable profiles for ten replays each. The Borg profiles share one observed "
        f"{len(trace.tasks)}-task window. Borg deadlines and both energy profiles are simulated.", "",
        "A policy meets the service target when it preserves completions and stays within two percentage "
        "points of immediate EDF's on-time rate in every scenario, aggregating the ten repetitions "
        "within each scenario.", "",
        "| Family | Seeds meeting service target | Worst on-time gap versus EDF |",
        "| --- | ---: | ---: |",
    ]
    for row in families:
        lines.append(
            f"| {row['family']} | {row['seeds_passing_service_screen']}/{row['seeds_total']} "
            f"| {row['worst_on_time_delta_vs_edf_pp']:+.2f} pp |"
        )
    lines.extend([
        "", "## Grid electricity among policies meeting the service target", "",
        "| Workload | Policy | Grid Wh per completed job | Change versus EDF |",
        "| --- | --- | ---: | ---: |",
    ])
    for row in summary:
        if row["scenario"] == "all" and row["policy"] in passed:
            grid = row["pooled_grid_wh_per_completed_job"]
            delta = row["pooled_grid_delta_vs_edf_pct"]
            energy = f"{grid:.5f}" if grid is not None else "Undefined"
            change = f"{delta:+.2f}%" if delta is not None else "Undefined"
            lines.append(f"| {row['dataset']} | {row['policy']} | {energy} | {change} |")
    lines.extend([
        "", "[Per-case runs](runs.csv) · [Scenario summaries](summary.csv) · [Service screen](service_screen.csv) "
        "· [Family summaries](family_summary.csv) · [Frozen inputs](study.json)", "",
    ])
    atomic_text(output / "report.md", "\n".join(lines))
    save_json(output / "snapshot.json", {
        "study_sha256": file_sha256(output / "study.json"), "runs": len(rows),
        "files": {filename: file_sha256(output / filename) for filename in (*tables, "report.md")},
        "summary": summary, "service_screen": screened, "families": families,
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("results/confirmation"))
    parser.add_argument("--training-root", type=Path, default=Path("results/model_improvement/training"))
    parser.add_argument("--validation-study", type=Path, default=Path("results/model_improvement/validation/study.json"))
    parser.add_argument("--guard-study", type=Path, default=Path("results/wait_guard_validation/study.json"))
    parser.add_argument("--borg-cache", type=Path, default=Path("results/borg_workloads/source"))
    parser.add_argument("--max-new-seeds", type=int, choices=range(1, len(SEEDS) + 1), default=len(SEEDS))
    args = parser.parse_args()

    import torch

    torch.set_num_threads(1)
    windows = (*WINDOWS, BORG_WINDOW)
    trace, counts = build_workloads(read_windows(get_shards(args.borg_cache), windows), windows)[-1]
    validation = load_json(args.validation_study)
    models = load_models(args.training_root, expected_hashes={
        entry["policy"]: entry["checkpoint_sha256"] for entry in validation["models"]
    })
    fingerprints = [entry for _, _, _, entry in models]
    guard_study = load_json(args.guard_study)
    if validation["models"] != fingerprints or validation["guard"] != asdict(GUARD) or guard_study["guard"] != asdict(GUARD):
        raise ValueError("Confirmation requires the same models and guard settings as Phase 5B validation")
    settings = guard_study["renewable_edf"]
    trace_path = args.output / "borg_confirmation.json"
    manifest = args.output / "study.json"
    checkpoint_dir = args.output / "checkpoints"
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    trace_data = asdict(trace)
    if trace_path.exists():
        if load_json(trace_path) != json.loads(json.dumps(trace_data)):
            raise ValueError("Borg confirmation workload has changed")
    else:
        save_json(trace_path, trace_data)
    study = {
        "seeds": SEEDS, "servers": SERVER_COUNT, "guard": asdict(GUARD), "renewable_edf": settings,
        "on_time_tolerance_pp": 100 * ON_TIME_TOLERANCE, "references": REFERENCES, "models": fingerprints,
        "borg": {"window": asdict(BORG_WINDOW), "filter_counts": counts,
                 "workload_sha256": file_sha256(trace_path), "source_shard_sha256": SHARD_CHECKSUMS},
        "code_sha256": code_fingerprints(), "python": platform.python_version(),
        "packages": {name: version(name) for name in ("gymnasium", "numpy", "stable-baselines3", "torch")},
    }
    if manifest.exists():
        if load_json(manifest) != json.loads(json.dumps(study)):
            raise ValueError("Frozen inputs have changed. Restore them or use a separate output directory.")
    else:
        if any(checkpoint_dir.glob("seed_*.json")):
            raise ValueError("Cannot reuse saved seed results without the frozen study manifest")
        save_json(manifest, study)

    all_rows = []
    new_seeds = 0
    policies = (*REFERENCES, *(label for label, _, _, _ in models))
    for seed in SEEDS:
        cases = tuple(paired_cases(trace, (seed,)))
        path = checkpoint_dir / f"seed_{seed}.json"
        if path.exists():
            checkpoint = load_json(path)
            if (not isinstance(checkpoint, dict) or checkpoint["sha256"] != rows_digest(checkpoint["rows"])):
                raise ValueError(f"Saved confirmation seed {seed} failed validation")
            rows = checkpoint["rows"]
            check_seed(rows, cases, policies)
            print(f"Reused seed {seed} ({len(rows)} runs)", flush=True)
        else:
            if new_seeds == args.max_new_seeds:
                break
            rows = evaluate_seed(cases, models, settings)
            check_seed(rows, cases, policies)
            save_json(path, {"sha256": rows_digest(rows), "rows": rows})
            new_seeds += 1
            print(f"Saved seed {seed} ({len(rows)} runs)", flush=True)
        all_rows.extend(rows)
    else:
        write_results(args.output, all_rows, fingerprints, trace)
        print(f"Wrote confirmation results for {len(all_rows)} runs to {args.output}", flush=True)
        return
    print("Checkpoint saved. Rerun the same command to continue.", flush=True)


if __name__ == "__main__":
    main()
