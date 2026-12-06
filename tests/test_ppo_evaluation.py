import pytest

from evaluation.ppo_evaluation import held_out_cases, summarize
from evaluation.synthetic_heuristics import TEST_SEEDS, VALIDATION_SEEDS
from simulation.trace_workload import TraceTask, TraceWorkload


def test_zero_completion_runs_keep_energy_and_jobs_in_the_pooled_denominators():
    def row(policy, seed, completed, on_time, grid_wh):
        return {
            "dataset": "borg", "scenario": "flat", "case_seed": seed, "policy": policy,
            "offered_jobs": 2, "completed_jobs": completed, "on_time_jobs": on_time,
            "late_completed_jobs": completed - on_time, "unfinished_jobs": 2 - completed,
            "rejected_jobs": 0, "grid_kwh": grid_wh / 1000, "total_kwh": grid_wh / 500,
            "grid_wh_per_completed_job": grid_wh / completed if completed else None,
            "median_queue_delay_s": 0.0 if completed else None, "deferral_steps": 0,
        }

    summary = summarize([
        row("edf", 1, 2, 2, 2), row("ppo_44", 1, 0, 0, 1),
        row("edf", 2, 2, 2, 2), row("ppo_44", 2, 2, 2, 1),
        row("edf", 3, 2, 2, 2), row("ppo_44", 3, 2, 1, 1),
    ])
    ppo = next(item for item in summary if item["scenario"] == "all" and item["policy"] == "ppo_44")
    assert ppo["pooled_grid_wh_per_completed_job"] == 0.75
    assert ppo["on_time_pct"] == 50
    assert ppo["unfinished_jobs"] == 2
    assert ppo["zero_completion_runs"] == 1
    assert ppo["paired_grid_service_wins_vs_edf"] == 1


def test_held_out_replays_share_the_borg_jobs_across_profiles_and_keep_test_seeds_separate():
    task = TraceTask(1, 0, 5_000_000, 5_000_000, 7_000_000, 0.1, 0.2)
    trace = TraceWorkload("test", 0, 10_000_000, 15_000_000, (task,))
    cases = list(held_out_cases(trace))
    synthetic = [case for case in cases if case.dataset == "synthetic"]
    borg = [case for case in cases if case.dataset == "borg"]

    assert len(synthetic) == 80 and len(borg) == 20
    assert {case.seed for case in synthetic} == set(TEST_SEEDS)
    assert set(TEST_SEEDS).isdisjoint(VALIDATION_SEEDS)
    assert borg[0].jobs is borg[1].jobs
    assert borg[0].horizon == borg[1].horizon
    assert [case.renewable_fraction for case in borg[:2]] == [0.5, None]
    with pytest.raises(ValueError, match="held-out"):
        list(held_out_cases(TraceWorkload("validation", 0, 10_000_000, 15_000_000, (task,))))
