import numpy as np
import pytest

from environment.datacenter import DataCenter
from environment.job import Job
from environment.server import Server
from rl.datacenter_env import GreenSchedEnv
from rl.training_workloads import TrainingWorkloads
from schedulers.edf import EarliestDeadlineFirstScheduler
from simulation.energy_model import EnergyModel
from simulation.renewable_model import RenewableEnergyModel
from simulation.simulator import Simulation
from simulation.trace_workload import TraceTask, TraceWorkload


def test_work_is_hidden_until_completion():
    short_job = Job(0, 10, 2, deadline=12, work_required=1)
    long_job = Job(0, 10, 2, deadline=12, work_required=3)
    short_env = GreenSchedEnv(num_servers=1, jobs_per_episode=1)
    long_env = GreenSchedEnv(num_servers=1, jobs_per_episode=1)

    short_observation, _ = short_env.reset(seed=42, options={"jobs": [short_job]})
    long_observation, _ = long_env.reset(seed=42, options={"jobs": [long_job]})
    np.testing.assert_array_equal(short_observation, long_observation)

    short_env.step(0)
    long_env.step(0)
    assert short_env.data_center.get_completion_records()[0]["completion_time"] == 1
    assert long_env.data_center.get_completion_records() == []
    long_env.step(long_env.wait_action)
    long_env.step(long_env.wait_action)
    assert long_env.data_center.get_completion_records()[0]["completion_time"] == 3


def test_episodes_vary_and_explicit_seed_replays_workload():
    env = GreenSchedEnv(seed=42)
    first_observation, _ = env.reset()
    next_observation, _ = env.reset()
    replay_observation, _ = env.reset(seed=42)
    replay_next_observation, _ = env.reset()

    assert not np.array_equal(first_observation, next_observation)
    np.testing.assert_array_equal(first_observation, replay_observation)
    np.testing.assert_array_equal(next_observation, replay_next_observation)


@pytest.mark.parametrize("threshold", [None, 0.6])
def test_ppo_timing_actions_replay_the_shared_edf_decisions(threshold):
    jobs = [
        Job(1, 30, 4, deadline=20, work_required=2),
        Job(2, 60, 8, deadline=4, work_required=1),
        Job(3, 80, 2, deadline=8, arrival_time=2, work_required=2),
    ]
    profile = RenewableEnergyModel(constant_availability=0.4)
    policy = EarliestDeadlineFirstScheduler(renewable_threshold=threshold, urgency_margin=3)
    expected = Simulation(
        DataCenter([Server(1), Server(2)]), policy, jobs, profile, EnergyModel(), horizon=24,
    ).run()

    env = GreenSchedEnv(num_servers=2, edf_timing=True, horizon=24, renewable_model=profile)
    observation, _ = env.reset(options={"jobs": jobs})
    assert env.action_space.n == 2
    assert observation[-4] == pytest.approx(0.6)
    for _ in range(24):
        candidate = env.simulation.scheduler_decision(policy)
        action = env.wait_action if candidate is None or candidate.server_id is None else 0
        _, _, terminated, truncated, info = env.step(action)
        if terminated or truncated:
            break

    assert expected == info["episode_results"]


def test_timing_reward_uses_completion_and_grid_electricity():
    job = Job(1, 20, 2, deadline=10, work_required=1)
    env = GreenSchedEnv(num_servers=1, edf_timing=True, horizon=2,
                        renewable_model=RenewableEnergyModel(constant_availability=1.0))
    env.reset(options={"jobs": [job]})

    _, wait_reward, _, _, _ = env.step(env.wait_action)
    _, finish_reward, terminated, _, _ = env.step(0)

    assert wait_reward == 0
    assert finish_reward == 0.5
    assert terminated


def test_timing_horizon_is_terminal_even_with_unfinished_jobs():
    job = Job(1, 20, 2, deadline=10, work_required=3)
    env = GreenSchedEnv(num_servers=1, edf_timing=True, horizon=1,
                        renewable_model=RenewableEnergyModel(constant_availability=1.0))
    env.reset(options={"jobs": [job]})

    _, reward, terminated, truncated, info = env.step(0)

    assert (terminated, truncated) == (True, False)
    assert reward == -5
    assert info["episode_results"]["unfinished_jobs"] == 1


def test_training_workload_factory_is_seeded_and_refuses_a_held_out_split():
    tasks = tuple(
        TraceTask(index, 0, index * 5_000_000, index * 5_000_000, (index + 2) * 5_000_000, 0.2, 0.1)
        for index in range(60)
    )
    trace = TraceWorkload("train", 0, 300_000_000, 400_000_000, tasks)
    workloads = TrainingWorkloads(trace)
    env = GreenSchedEnv(edf_timing=True, episode_factory=workloads)
    sources = {env.reset(seed=seed, options={})[1]["workload_source"] for seed in range(12)}
    assert sources == {"synthetic", "borg_train"}

    first, _ = env.reset(seed=7)
    replay, _ = env.reset(seed=7)
    np.testing.assert_array_equal(first, replay)
    with pytest.raises(ValueError, match="training split"):
        TrainingWorkloads(TraceWorkload("test", 0, 300_000_000, 400_000_000, tasks))


def test_queue_features_include_pending_jobs_and_age_of_oldest_wait():
    jobs = [
        Job(1, 100, 16, deadline=20, work_required=3),
        Job(2, 100, 16, arrival_time=1, deadline=5, work_required=1),
    ]
    env = GreenSchedEnv(num_servers=1, edf_timing=True, queue_features=True, horizon=6)
    observation, _ = env.reset(options={"jobs": jobs})
    assert observation.shape == (9,)
    assert observation[-2:] == pytest.approx([1 / 50, 0])

    env.step(0)
    observation, *_ = env.step(env.wait_action)
    assert env.dispatch_request is None
    assert observation[-2:] == pytest.approx([1 / 50, 1 / 180])

    env.step(env.wait_action)
    observation, *_ = env.step(0)
    assert observation[-2:] == pytest.approx([0, 0])


def test_extended_borg_changes_some_borg_episodes_and_reuses_existing_synthetic_cases():
    tasks = tuple(
        TraceTask(index, 0, index * 5_000_000, index * 5_000_000, (index + 2) * 5_000_000, 0.2, 0.1)
        for index in range(150)
    )
    trace = TraceWorkload("train", 0, 750_000_000, 900_000_000, tasks)
    short = TrainingWorkloads(trace)
    extended = TrainingWorkloads(trace, extended_borg=True)

    sources = set()
    for seed in range(30):
        before, after = short(seed), extended(seed)
        sources.add(after["workload_source"])
        if after["workload_source"] == "borg_train_extended":
            assert len(after["jobs"]) == 120
            assert after["horizon"] == trace.evaluation_horizon()
            assert before["workload_source"] == "borg_train"
        else:
            assert (after["workload_source"], after["horizon"]) == (before["workload_source"], before["horizon"])
            assert [job.scheduler_request() for job in after["jobs"]] == [
                job.scheduler_request() for job in before["jobs"]
            ]
    assert sources == {"synthetic", "borg_train", "borg_train_extended"}


def main():
    print("Creating GreenSchedEnv...")

    env = GreenSchedEnv(
        num_servers=5,
        cpu_capacity=100,
        memory_capacity=16,
        jobs_per_episode=10,
        seed=42,
    )

    observation, info = env.reset(seed=42)

    print("\nInitial observation:")
    print(observation)

    print("\nObservation shape:")
    print(observation.shape)

    print("\nExpected shape:")
    print(env.observation_space.shape)

    assert observation.shape == (15,)
    assert observation.shape == env.observation_space.shape

    print("\nInitial simulation time:")
    print(env.current_time)

    # Take a few scheduling actions.
    for step_number in range(5):
        action = step_number % env.num_servers

        observation, reward, terminated, truncated, info = env.step(action)

        print(f"\nStep {step_number + 1}")
        print(f"Action: {action}")
        print(f"Simulation time: {env.current_time}")
        print(f"Reward: {reward}")
        print(f"Info: {info}")
        print(f"Observation shape: {observation.shape}")

        assert observation.shape == (15,)

        if terminated or truncated:
            break

    print("\nBasic GreenSchedEnv test passed.")


if __name__ == "__main__":
    main()
