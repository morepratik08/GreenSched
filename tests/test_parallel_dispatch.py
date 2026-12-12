import pytest

from environment.datacenter import DataCenter
from environment.job import Job
from environment.runtime_model import HardwareProfile, RuntimeModel
from environment.server import Server
from rl.datacenter_env import GreenSchedEnv
from schedulers.edf import EarliestDeadlineFirstScheduler
from schedulers.greedy import GreedyLeastLoadedScheduler
from simulation.energy_model import EnergyModel
from simulation.renewable_model import RenewableEnergyModel
from simulation.simulator import Simulation


def run(jobs, servers, *, scheduler=None, horizon=10, runtime_model=None, service_rate=None):
    return Simulation(
        DataCenter(servers, runtime_model=runtime_model, service_rate=service_rate),
        scheduler or EarliestDeadlineFirstScheduler(), jobs, RenewableEnergyModel(0.1), EnergyModel(),
        horizon=horizon, parallel_dispatch=True,
    ).run()


def test_parallel_dispatch_fills_idle_capacity_and_backfills_fifo():
    jobs = [Job(i, 100, 1, 2, 2) for i in range(3)]
    result = run(jobs, [Server(i) for i in range(3)])
    assert result["on_time_jobs"] == 3
    assert {job["start_time"] for job in result["completion_records"]} == {0}

    jobs = [Job(0, 80, 1, 6, 10), Job(1, 50, 1, 1, 9, arrival_time=1),
            Job(2, 10, 1, 1, 3, arrival_time=1)]
    result = run(jobs, [Server(0)], scheduler=GreedyLeastLoadedScheduler())
    assert result["on_time_jobs"] == 3
    assert result["job_records"][2]["start_time"] == 1


def test_horizon_reports_requested_jobs_and_never_admits_at_cutoff():
    jobs = [Job(0, 100, 1, 1, 2), Job(1, 100, 1, 1, 2, arrival_time=1)]
    result = run(jobs, [Server(0)], horizon=1)
    assert result["requested_jobs"] == 2
    assert result["released_jobs"] == result["completed_jobs"] == result["unreleased_jobs"] == 1
    assert result["requested_on_time_rate"] == 0.5
    assert result["on_time_completion_rate"] == 0.5 and result["released_on_time_rate"] == 1.0
    assert result["job_records"][1]["status"] == "unreleased"

    env = GreenSchedEnv(edf_timing=True, horizon=1, renewable_model=RenewableEnergyModel(1))
    env.reset(options={"jobs": [Job(0, 1, 1, 1, 1, arrival_time=5)]})
    _, reward, terminated, _, info = env.step(env.wait_action)
    assert terminated and reward == -5
    assert info["episode_results"]["unresolved_jobs"] == 1


def test_fractional_deadline_and_memory_boundaries():
    result = run([Job(0, 1, 1, 0.021, 3)], [Server(0)], service_rate=lambda *_: 0.007)
    assert result["on_time_jobs"] == 1
    server = Server(0, memory_capacity=1)
    assert all(server.assign_job(Job(i, 1, 1 / 9, 1, 1)) for i in range(9))
    assert not server.can_accept_job(1, 0.001)
    assert server.get_memory_utilization() == pytest.approx(100)


def test_hardware_margin_and_flat_signal_prevent_unproductive_waiting():
    model = RuntimeModel(HardwareProfile(cores=1, clock_ghz=4, operations_per_cycle=1))
    result = run([Job(0, 100, 1, 20, 5, input_units=4)], [Server(0)], runtime_model=model,
                 scheduler=EarliestDeadlineFirstScheduler(renewable_threshold=0.5, urgency_margin=20))
    record = result["completion_records"][0]
    assert record["start_time"] == 0 and record["completion_time"] == 5
    assert record["estimated_runtime_at_start"] == record["modeled_runtime_at_start"] == 4


def test_hardware_bandwidth_is_shared():
    model = RuntimeModel(HardwareProfile(memory_bandwidth_gb_s=8))
    server = Server(0)
    for i in range(2):
        server.assign_job(Job(i, 50, 1, 16, 10, "Memory", input_units=4))
    assert sum(model.processing_rate(job, server) * 4 for job in server.running_jobs) <= 8


def test_capacity_limits_renewable_generation_independently_of_workload():
    result = Simulation(DataCenter([Server(0)]), EarliestDeadlineFirstScheduler(), [Job(0, 100, 16, 1, 1)],
                        RenewableEnergyModel(1, capacity_kw=0.2), EnergyModel(facility_multiplier=2), horizon=1).run()
    assert 3600 * result["total_energy_kwh"] == pytest.approx(1)
    assert 3600 * result["renewable_energy_kwh"] == pytest.approx(0.2)
