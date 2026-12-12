import pytest

from environment.datacenter import DataCenter
from environment.job import Job
from environment.runtime_model import HardwareProfile, RuntimeModel
from environment.server import Server
from schedulers.edf import EarliestDeadlineFirstScheduler
from simulation.energy_model import EnergyModel
from simulation.renewable_model import RenewableEnergyModel
from simulation.simulator import Simulation


def test_runtime_estimate_learns_from_progress_without_reading_private_work_at_dispatch():
    model = RuntimeModel(HardwareProfile(cores=1, clock_ghz=4, operations_per_cycle=1), alpha=0.5)
    server = Server(0)
    faster_job = Job(1, 100, 2, deadline=10, input_units=4, work_required=16)
    slower_job = Job(2, 100, 2, deadline=10, input_units=4, work_required=32)
    assert model.estimate_runtime(faster_job.scheduler_request(), server) == 4
    assert model.estimate_runtime(slower_job.scheduler_request(), server) == 4

    data_center = DataCenter([server], runtime_model=model)
    assert data_center.assign_job(slower_job, server.server_id)
    data_center.advance_time(1)
    estimate = data_center.get_running_runtime_estimates()[0]
    assert estimate["estimated_input_rate"] == pytest.approx(0.75)
    assert estimate["estimated_remaining_time"] == pytest.approx(3.5 / 0.75)
    assert model.estimate_runtime(faster_job.scheduler_request(), server) == pytest.approx(4 / 0.75)

    data_center.advance_time(7)
    record = data_center.get_completion_records()[0]
    assert record["estimated_runtime_at_start"] == 4
    assert record["runtime"] == 8


@pytest.mark.parametrize(("deadline", "input_units", "expected_start"), [(4.5, 4, 0), (6, 4, 2), (6, None, 0)])
def test_renewable_edf_waits_only_when_runtime_estimate_leaves_a_full_dispatch_interval(
    deadline, input_units, expected_start,
):
    model = RuntimeModel(HardwareProfile(cores=1, clock_ghz=4, operations_per_cycle=1))
    job = Job(1, 100, 2, deadline=deadline, input_units=input_units, work_required=16 if input_units else 4)
    result = Simulation(
        DataCenter([Server(0)], runtime_model=model),
        EarliestDeadlineFirstScheduler(renewable_threshold=0.5),
        [job], RenewableEnergyModel(constant_availability=0.1), EnergyModel(), horizon=8,
    ).run()
    assert result["completion_records"][0]["start_time"] == expected_start
    assert result["deferral_steps"] == expected_start


def test_hardware_model_accounts_for_bandwidth_and_contention():
    model = RuntimeModel(HardwareProfile(cache_bandwidth_gb_s=12, memory_bandwidth_gb_s=16))
    server = Server(0)
    job = Job(1, 50, 4, deadline=10, job_type="Memory", input_units=1, work_required=4)
    assert model.processing_rate(job, server) == 3
    assert server.assign_job(Job(2, 50, 12, deadline=10, work_required=4))
    assert model.processing_rate(job, server) == pytest.approx(4 / 1.75)
