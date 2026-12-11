"""Serve the frozen models and confirmation metrics used in the dashboard."""

import csv
from functools import lru_cache
from pathlib import Path

from evaluation.model_improvement import FAMILIES
from evaluation.ppo_evaluation import MODEL_SEEDS


RESULTS_ROOT = Path(__file__).resolve().parents[1] / "results"
TRAINING_ROOT = RESULTS_ROOT / "model_improvement" / "training"
CONFIRMATION_ROOT = RESULTS_ROOT / "confirmation"


@lru_cache(maxsize=9)
def load_checkpoint(path, algorithm):
    import torch
    from stable_baselines3 import DQN, PPO

    torch.set_num_threads(1)
    model_type = PPO if algorithm == "ppo" else DQN
    return model_type.load(path, device="cpu")


def confirmation_results(root=CONFIRMATION_ROOT):
    with (root / "service_screen.csv").open(encoding="utf-8", newline="") as source:
        service = {row["policy"]: row for row in csv.DictReader(source)}
    with (root / "summary.csv").open(encoding="utf-8", newline="") as source:
        summary = {(row["dataset"], row["policy"]): row for row in csv.DictReader(source)
                   if row["scenario"] == "all"}

    rows = []
    for family, _, _ in FAMILIES:
        for seed in MODEL_SEEDS:
            policy = f"{family}_seed_{seed}"
            screened = service[policy]
            rows.append({
                "family": family,
                "seed": seed,
                "passes_service": screened["passes_service_screen"] == "True",
                "worst_on_time_gap_pp": float(screened["worst_on_time_delta_vs_edf_pp"]),
                "synthetic_grid_change_pct": grid_change(summary["synthetic", policy]),
                "borg_grid_change_pct": grid_change(summary["borg", policy]),
            })
    return rows


def grid_change(row):
    value = row["pooled_grid_delta_vs_edf_pct"]
    return float(value) if value else None
