import pytest

from environment.server import Server
from environment.datacenter import DataCenter
from environment.job import Job
from rl.datacenter_env import GreenSchedEnv
from simulation.job_generator import generate_jobs
from simulation.renewable_model import RenewableEnergyModel
from simulation.energy_model import EnergyModel
from simulation.simulator import Simulation

from schedulers.round_robin import RoundRobinScheduler
from schedulers.greedy import GreedyLeastLoadedScheduler


def test_simulation():

    # Create servers
    servers = [
        Server(
            server_id=1,
            cpu_capacity=100,
            memory_capacity=16
        ),
        Server(
            server_id=2,
            cpu_capacity=100,
            memory_capacity=16
        )
    ]

    # Create DataCenter
    data_center = DataCenter(servers)

    # Generate reproducible jobs
    jobs = generate_jobs(
        num_jobs=5,
        seed=42
    )

    # Create components
    scheduler = RoundRobinScheduler()
    renewable_model = RenewableEnergyModel()
    energy_model = EnergyModel()

    # Create simulation
    simulation = Simulation(
        data_center=data_center,
        scheduler=scheduler,
        jobs=jobs,
        renewable_model=renewable_model,
        energy_model=energy_model
    )

    # Run simulation
    results = simulation.run()

    print("\nSimulation Results")
    print("------------------")

    for key, value in results.items():
        print(f"{key}: {value}")

    # Basic checks
    assert isinstance(results, dict)

    assert results["total_jobs"] == 5

    assert results["completed_jobs"] >= 0

    assert results["total_energy_kwh"] >= 0

    assert results["renewable_energy_kwh"] >= 0

    assert results["grid_energy_kwh"] >= 0

    assert 0.0 <= results["renewable_utilization"] <= 1.0

    assert results["simulation_time"] >= 0

    print("\nSimulation test passed.")


def test_job_waits_then_finishes_late_without_being_counted_twice():
    job = Job(1, 10, 2, deadline=2, arrival_time=1, work_required=2)
    sim = Simulation(
        DataCenter([Server(0)]), None, [job], RenewableEnergyModel(), EnergyModel(), horizon=6,
    )

    assert sim.current_request is None
    sim.step()
    assert sim.current_request.absolute_deadline == 3
    assert sim.step()["valid_action"]
    info = sim.step(0)
    assert info["assignment_success"]
    assert info["missed_deadline_job_ids"] == [1]
    assert info["overdue_job_ids"] == [1]

    info = sim.step()
    assert info["missed_deadline_job_ids"] == []
    assert info["overdue_job_ids"] == []
    record, = info["completed_job_records"]
    assert record["completion_time"] == 4
    assert record["queue_delay"] == 1
    assert record["runtime"] == 2
    assert sim.get_results()["deadline_violations"] == 1


def test_completion_at_deadline_counts_as_on_time():
    job = Job(1, 10, 2, deadline=2, arrival_time=1, work_required=2)
    sim = Simulation(
        DataCenter([Server(0)]), RoundRobinScheduler(), [job],
        RenewableEnergyModel(), EnergyModel(), horizon=3,
    )
    results = sim.run()

    assert results["on_time_completion_rate"] == 1
    assert results["deadline_violations"] == 0
    assert results["completion_records"][0]["completion_time"] == 3


def test_heuristics_cannot_observe_hidden_work_of_waiting_or_running_jobs():
    class ObservingScheduler(RoundRobinScheduler):
        def schedule(self, job, data_center):
            visible_jobs = [job]
            for server in data_center.get_servers():
                visible_jobs.extend(server.running_jobs)
            assert all(not hasattr(visible, "_work_required") for visible in visible_jobs)
            assert all(not hasattr(visible, "execution_time") for visible in visible_jobs)
            return super().schedule(job, data_center)

    jobs = [Job(i, 20, 2, deadline=4, work_required=2) for i in range(2)]
    result = Simulation(
        DataCenter([Server(0)]), ObservingScheduler(), jobs, RenewableEnergyModel(), EnergyModel(),
    ).run()

    assert result["completed_jobs"] == 2


def test_horizon_keeps_overdue_pending_jobs_and_rejects_only_impossible_jobs():
    jobs = [
        Job(1, 100, 16, deadline=1, work_required=10),
        Job(2, 101, 1, deadline=1, work_required=1),
        Job(3, 100, 16, deadline=1, work_required=1),
        Job(4, 100, 16, deadline=1, work_required=1, arrival_time=3),
    ]
    sim = Simulation(
        DataCenter([Server(0)]), None, jobs, RenewableEnergyModel(), EnergyModel(), horizon=2,
    )

    sim.step(0)
    info = sim.step(0)
    assert not info["valid_action"]
    assert info["overdue_job_ids"] == [1, 3]
    assert sim.finished
    results = sim.get_results()
    assert results["total_jobs"] == 3
    assert results["unfinished_jobs"] == 2
    assert results["rejected_jobs"] == 1
    assert results["unreleased_jobs"] == 1


def test_variable_progress_charges_for_actual_resource_use_within_a_tick():
    job = Job(1, 100, 16, deadline=3, work_required=1)

    def service_rate(job, server, time):
        return 0 if time < 1 else 2

    dc = DataCenter([Server(0)], service_rate=service_rate)
    sim = Simulation(
        dc, RoundRobinScheduler(), [job], RenewableEnergyModel(constant_availability=0.25),
        EnergyModel(), horizon=2,
    )
    result = sim.run()

    assert result["completion_records"][0]["runtime"] == 1.5
    assert dc.get_server(0).cpu_used == dc.get_server(0).memory_used == 0
    assert result["total_energy_kwh"] == pytest.approx((0.5 * 1.5 + 0.1 * 0.5) / 3600)
    assert result["grid_energy_kwh"] == pytest.approx(result["total_energy_kwh"] * 0.75)
    assert result["average_cpu_utilization"] == pytest.approx(75)


@pytest.mark.parametrize("scheduler_type", [RoundRobinScheduler, GreedyLeastLoadedScheduler])
def test_heuristic_and_gym_adapter_replay_to_identical_metrics(scheduler_type):
    jobs = generate_jobs(6, seed=17, arrival_interval=2)
    profile = RenewableEnergyModel(constant_availability=0.4)
    sim = Simulation(
        DataCenter([Server(0), Server(1)]), scheduler_type(), jobs,
        profile, EnergyModel(), horizon=41,
    )
    heuristic_result = sim.run()

    env = GreenSchedEnv(num_servers=2, horizon=41, renewable_model=profile)
    env.reset(options={"jobs": jobs})
    scheduler = scheduler_type()
    while True:
        request = env.simulation.current_request
        choice = scheduler.schedule(request, env.data_center) if request is not None else None
        _, _, terminated, truncated, info = env.step(env.wait_action if choice is None else choice)
        if terminated or truncated:
            break

    assert info["episode_results"] == heuristic_result


if __name__ == "__main__":
    test_simulation()
