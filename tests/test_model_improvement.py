import pytest

from evaluation.model_improvement import FAMILIES, compare_families


def test_family_comparison_retains_the_weakest_seed_and_undefined_energy():
    summary, screened, fingerprints = [], [], []
    for family, _, _ in FAMILIES:
        for seed in (42, 43, 44):
            policy = f"{family}_{seed}"
            fingerprints.append({"family": family, "policy": policy, "training_seconds": seed})
            screened.append({"policy": policy, "passes_service_screen": seed != 44,
                             "worst_on_time_delta_vs_edf_pp": 42 - seed, "zero_completion_runs": int(seed == 44)})
            for dataset in ("synthetic", "borg"):
                summary.append({"dataset": dataset, "scenario": "all", "policy": policy,
                                "on_time_delta_vs_edf_pp": 42 - seed,
                                "pooled_grid_delta_vs_edf_pct": None if seed == 44 else seed - 43})

    for row in compare_families(summary, screened, fingerprints):
        assert row["seeds_passing_service_screen"] == 2
        assert row["seeds_total"] == 3
        assert row["worst_seed"] == row["family"] + "_44"
        assert row["worst_on_time_delta_vs_edf_pp"] == -2
        assert row["zero_completion_runs"] == 1
        assert row["synthetic_mean_grid_delta_pct"] == pytest.approx(-0.5)
        assert row["borg_seeds_with_defined_grid_delta"] == 2
