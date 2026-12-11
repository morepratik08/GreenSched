import pytest

from environment.job import Job
from evaluation.wait_guard_validation import service_screen, validation_cases
from rl.datacenter_env import GreenSchedEnv
from schedulers.dispatch_guard import DispatchGuard
from simulation.trace_workload import TraceWorkload


def test_dispatch_guard_uses_inclusive_deadline_and_queue_age_limits():
    guard = DispatchGuard(urgency_margin_s=2, max_queue_age_s=10)
    urgent = Job(1, 1, 1, deadline=6, work_required=1).scheduler_request()
    flexible = Job(2, 1, 1, deadline=20, work_required=1).scheduler_request()

    assert guard.override_reason(urgent, 3) is None
    assert guard.override_reason(urgent, 4) == "deadline"
    assert guard.override_reason(flexible, 9) is None
    assert guard.override_reason(flexible, 10) == "queue_age"
    with pytest.raises(ValueError, match="max_queue_age_s"):
        DispatchGuard(max_queue_age_s=float("inf"))


def test_an_override_dispatches_the_same_job_and_counts_its_reason():
    jobs = [
        Job(1, 1, 1, deadline=2, work_required=1),
        Job(2, 1, 1, deadline=20, work_required=1),
    ]
    env = GreenSchedEnv(num_servers=1, edf_timing=True, horizon=4, dispatch_guard=DispatchGuard(1, 2))
    env.reset(options={"jobs": jobs})

    _, _, _, _, info = env.step(env.wait_action)
    assert not info["assignment_success"]
    assert "guard_override_reason" not in info
    _, _, _, _, info = env.step(env.wait_action)
    assert info["guard_override_reason"] == "deadline"
    assert info["completed_job_records"][0]["job_id"] == 1
    _, _, _, _, info = env.step(env.wait_action)
    assert info["guard_override_reason"] == "queue_age"
    _, _, terminated, _, info = env.step(env.wait_action)

    assert terminated
    assert info["episode_results"]["guard_overrides"] == 2
    assert info["episode_results"]["guard_deadline_overrides"] == 1
    assert info["episode_results"]["guard_queue_age_overrides"] == 1
    assert info["episode_results"]["deferral_steps"] == 1


def test_guard_only_overrides_wait_when_the_candidate_is_feasible():
    jobs = [
        Job(1, 100, 16, deadline=5, work_required=2),
        Job(2, 100, 16, arrival_time=1, deadline=1, work_required=1),
    ]
    env = GreenSchedEnv(num_servers=1, edf_timing=True, horizon=3, dispatch_guard=DispatchGuard())
    env.reset(options={"jobs": jobs})
    _, _, _, _, dispatched = env.step(0)
    assert "guard_override_reason" not in dispatched
    assert env.dispatch_request is None

    _, _, _, _, blocked = env.step(env.wait_action)
    assert "guard_override_reason" not in blocked
    assert env.dispatch_request.job_id == 2
    _, _, _, _, result = env.step(env.wait_action)

    assert result["guard_override_reason"] == "deadline"
    assert result["episode_results"]["guard_overrides"] == 1
    assert result["episode_results"]["completed_jobs"] == 2


def test_service_screen_checks_each_scenario_and_rejects_fewer_completions():
    base = {"dataset": "synthetic", "scenario": "tight", "policy": "edf", "completed_jobs": 20,
            "on_time_delta_vs_edf_pp": 0, "zero_completion_runs": 0}
    relaxed = base | {"scenario": "relaxed"}
    guard_a = base | {"policy": "guarded_ppo", "on_time_delta_vs_edf_pp": -2}
    guard_b = relaxed | {"policy": "guarded_ppo", "completed_jobs": 19}

    results = {row["policy"]: row for row in service_screen([base, relaxed, guard_a, guard_b])}

    assert results["edf"]["passes_service_screen"]
    assert not results["guarded_ppo"]["passes_service_screen"]
    assert results["guarded_ppo"]["scenarios_below_target"] == "synthetic/relaxed"


def test_wait_guard_study_requires_the_borg_validation_split():
    with pytest.raises(ValueError, match="validation window"):
        list(validation_cases(TraceWorkload("test", 0, 1, 2, ())))
