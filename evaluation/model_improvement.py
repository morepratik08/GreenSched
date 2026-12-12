"""Compare equally budgeted guarded PPO and DQN runs on the Phase 5A validation set."""

import argparse
import csv
import hashlib
import json
from dataclasses import asdict
from io import BytesIO
from pathlib import Path
from statistics import mean

from evaluation.ppo_evaluation import MODEL_SEEDS, case_key, evaluation_row, evaluate_timing, file_sha256
from evaluation.synthetic_heuristics import VALIDATION_SEEDS, write_csv
from evaluation.wait_guard_validation import GUARD, OVERRIDE_FIELDS, service_screen, summarize_guard, validation_cases
from simulation.trace_workload import TraceWorkload


STEP_BUDGET = 50_176
FAMILIES = (
    ("ppo_guarded", "ppo", "guarded"),
    ("ppo_guarded_augmented", "ppo", "guarded_augmented"),
    ("dqn_guarded_augmented", "dqn", "guarded_augmented"),
)
REFERENCE_POLICIES = ("edf", "renewable_edf", "guard_only", *(f"guarded_ppo_{seed}" for seed in MODEL_SEEDS))


def read_metric(key, value):
    if key in {"dataset", "scenario", "policy", "renewable_profile"}:
        return value
    if not value:
        return None
    try:
        return int(value)
    except ValueError:
        return float(value)


def load_references(root, trace_path, cases):
    study = json.loads((root / "study.json").read_text(encoding="utf-8"))
    if (study["split"] != "validation" or tuple(study["case_seeds"]) != VALIDATION_SEEDS
            or study["guard"] != asdict(GUARD) or study["borg_validation_sha256"] != file_sha256(trace_path)):
        raise ValueError("The Phase 5A study does not match this validation configuration")

    with (root / "runs.csv").open(encoding="utf-8", newline="") as source:
        rows = [{key: read_metric(key, value) for key, value in row.items()}
                for row in csv.DictReader(source) if row["policy"] in REFERENCE_POLICIES]

    expected_cases = {(case.dataset, case.scenario, case.seed): case for case in cases}
    expected_pairs = {(key, policy) for key in expected_cases for policy in REFERENCE_POLICIES}
    if len(rows) != len(expected_pairs) or {(case_key(row), row["policy"]) for row in rows} != expected_pairs:
        raise ValueError("Phase 5A is missing matching reference runs")
    for row in rows:
        case = expected_cases[case_key(row)]
        if row["horizon_s"] != case.horizon or row["offered_jobs"] != len(case.jobs):
            raise ValueError("Reference workloads or horizons do not match the evaluation cases")
    return rows


def load_models(root, *, expected_hashes=None):
    from stable_baselines3 import DQN, PPO

    classes = {"ppo": PPO, "dqn": DQN}
    results = []
    augmented_exposure = {}
    for family, algorithm, variant in FAMILIES:
        augmented = variant == "guarded_augmented"
        for seed in MODEL_SEEDS:
            label = f"{family}_seed_{seed}"
            directory = root / label
            metadata = json.loads((directory / "run.json").read_text(encoding="utf-8"))
            expected = {
                "algorithm": algorithm, "variant": variant, "seed": seed, "decision_mode": "edf_timing",
                "trace": metadata["trace"] | {"split": "train"}, "dispatch_guard": asdict(GUARD),
                "queue_features": augmented, "extended_borg": augmented, "steps_before_run": 0,
                "steps_this_run": STEP_BUDGET, "total_model_steps": STEP_BUDGET, "device": "cpu",
            }
            if any(metadata[key] != value for key, value in expected.items()):
                raise ValueError(f"Unexpected training setup for {label}")
            exposure = metadata["steps_by_workload"]
            expected_sources = {"synthetic", "borg_train"} | ({"borg_train_extended"} if augmented else set())
            if set(exposure) != expected_sources or sum(exposure.values()) != STEP_BUDGET:
                raise ValueError(f"Unexpected workload exposure for {label}")
            if augmented and augmented_exposure.setdefault(seed, exposure) != exposure:
                raise ValueError(f"The augmented algorithms did not see equal workload exposure for seed {seed}")

            checkpoint = directory / "model.zip"
            data = checkpoint.read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            expected_digest = expected_hashes[label] if expected_hashes is not None else metadata.get("checkpoint_sha256")
            if expected_digest is not None and expected_digest != digest:
                raise ValueError(f"Checkpoint integrity check failed for {label}")
            model = classes[algorithm].load(BytesIO(data), device="cpu")
            if model.num_timesteps != STEP_BUDGET:
                raise ValueError(f"Checkpoint does not match the full step budget for {label}")
            results.append((label, model, augmented, {
                "policy": label, "family": family, "algorithm": algorithm, "seed": seed,
                "checkpoint_sha256": digest, "training_trace_sha256": metadata["trace"]["sha256"],
                "training_seconds": metadata["training_seconds"], "steps_by_workload": exposure,
            }))
    if len({item[-1]["training_trace_sha256"] for item in results}) != 1:
        raise ValueError("The nine models did not train on the same Borg training data")
    return results


def evaluate_models(cases, models):
    for case in cases:
        for label, model, augmented, _ in models:
            result = evaluate_timing(case, model, dispatch_guard=GUARD, queue_features=augmented)
            yield evaluation_row(case, label, result) | {field: result[field] for field in OVERRIDE_FIELDS}


def compare_families(summary, screened, fingerprints):
    aggregate = {(row["dataset"], row["policy"]): row for row in summary if row["scenario"] == "all"}
    screen = {row["policy"]: row for row in screened}
    rows = []
    for family, _, _ in FAMILIES:
        seeds = [entry for entry in fingerprints if entry["family"] == family]
        policies = [screen[entry["policy"]] for entry in seeds]
        worst = min(policies, key=lambda row: row["worst_on_time_delta_vs_edf_pp"])
        row = {
            "family": family,
            "seeds_passing_service_screen": sum(policy["passes_service_screen"] for policy in policies),
            "seeds_total": len(seeds), "worst_seed": worst["policy"],
            "worst_on_time_delta_vs_edf_pp": worst["worst_on_time_delta_vs_edf_pp"],
            "zero_completion_runs": sum(policy["zero_completion_runs"] for policy in policies),
            "mean_cpu_training_s": mean(entry["training_seconds"] for entry in seeds),
        }
        for dataset in ("synthetic", "borg"):
            aggregates = [aggregate[dataset, entry["policy"]] for entry in seeds]
            grid_deltas = [item["pooled_grid_delta_vs_edf_pct"] for item in aggregates
                           if item["pooled_grid_delta_vs_edf_pct"] is not None]
            row.update({
                f"{dataset}_mean_on_time_delta_pp": mean(item["on_time_delta_vs_edf_pp"] for item in aggregates),
                f"{dataset}_mean_grid_delta_pct": mean(grid_deltas) if grid_deltas else None,
                f"{dataset}_seeds_with_defined_grid_delta": len(grid_deltas),
            })
        rows.append(row)
    return rows


def write_report(output, families):
    lines = [
        "# GreenSched model improvement validation", "",
        "Three CPU seeds per model family used 50,176 environment steps each. The guarded PPO control "
        "kept the original observation and short Borg episodes. Augmented PPO and DQN both received "
        "queue size, oldest wait, and longer 120-task Borg blocks on a quarter of their Borg episodes.", "",
        "The comparison uses the 50 Phase 5A validation cases and preserves the original held-out results "
        "as a separate benchmark. EDF, renewable EDF, guard-only, and the three frozen guarded PPO policies "
        "are matched references. No confirmation results are included.", "",
        "| Model family | Seeds passing service target | Worst seed's on-time gap vs EDF | Synthetic grid change | Borg grid change | Wall seconds per CPU run |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in families:
        changes = [row[f"{dataset}_mean_grid_delta_pct"] for dataset in ("synthetic", "borg")]
        grid = [f"{change:+.2f}%" if change is not None else "Undefined" for change in changes]
        lines.append(f"| {row['family']} | {row['seeds_passing_service_screen']}/{row['seeds_total']} "
                     f"| {row['worst_on_time_delta_vs_edf_pp']:+.2f} pp | {grid[0]} | {grid[1]} "
                     f"| {row['mean_cpu_training_s']:.1f} |")
    lines.extend([
        "", "Grid changes are mean pooled Wh per completed job deltas versus immediate EDF over the seeds "
        "with a defined ratio. The service target preserves completions in each scenario and allows up to "
        "a two-point drop in on-time completion.", "",
        "[Per-case data](runs.csv) · [Scenario summary](summary.csv) · [Per-seed service screen](service_screen.csv) "
        "· [Family comparison](family_summary.csv) · [Study settings](study.json)",
    ])
    (output / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--training-root", type=Path, default=Path("results/model_improvement/training"))
    parser.add_argument("--reference-root", type=Path, default=Path("results/wait_guard_validation"))
    parser.add_argument("--borg-validation", type=Path, default=Path("results/borg_workloads/validation.json"))
    parser.add_argument("--output", type=Path, default=Path("results/model_improvement/validation"))
    args = parser.parse_args()

    import torch

    torch.set_num_threads(1)
    cases = tuple(validation_cases(TraceWorkload.load(args.borg_validation)))
    reference = load_references(args.reference_root, args.borg_validation, cases)
    models = load_models(args.training_root)
    fingerprints = [entry for _, _, _, entry in models]
    print(f"Comparing {len(models)} trained checkpoints across {len(cases)} matched cases", flush=True)
    rows = reference + list(evaluate_models(cases, models))
    summary = summarize_guard(rows)
    screened = service_screen(summary)
    families = compare_families(summary, screened, fingerprints)
    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output / "runs.csv", rows)
    write_csv(args.output / "summary.csv", summary)
    write_csv(args.output / "service_screen.csv", screened)
    write_csv(args.output / "family_summary.csv", families)
    write_report(args.output, families)
    (args.output / "study.json").write_text(json.dumps({
        "split": "validation", "case_seeds": VALIDATION_SEEDS, "guard": asdict(GUARD),
        "models": fingerprints, "reference_runs_sha256": file_sha256(args.reference_root / "runs.csv"),
        "borg_validation_sha256": file_sha256(args.borg_validation),
        "matched_cases": len(cases), "policy_runs": len(rows),
    }, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(rows)} policy runs to {args.output}", flush=True)


if __name__ == "__main__":
    main()
