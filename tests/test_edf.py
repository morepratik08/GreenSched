import pytest

from environment.datacenter import DataCenter
from environment.job import Job
from environment.server import Server
from schedulers.edf import EarliestDeadlineFirstScheduler
from simulation.energy_model import EnergyModel
from simulation.renewable_model import RenewableEnergyModel
from simulation.simulator import SchedulingState, Simulation


def test_edf_reorders_pending_jobs_and_skips_a_job_with_no_feasible_server():
    jobs = [
        Job(1, 60, 2, deadline=8, work_required=4),
        Job(2, 30, 2, deadline=10, arrival_time=1, work_required=1),
        Job(3, 80, 2, deadline=2, arrival_time=1, work_required=1),
        Job(4, 35, 2, deadline=4, arrival_time=1, work_required=1),
    ]
    result = Simulation(
        DataCenter([Server(0)]), EarliestDeadlineFirstScheduler(), jobs,
        RenewableEnergyModel(), EnergyModel(), horizon=10,
    ).run()

    starts = {record["job_id"]: record["start_time"] for record in result["completion_records"]}
    assert starts == {1: 0, 4: 1, 2: 2, 3: 4}


@pytest.mark.parametrize(
    ("time", "availability", "expected_server"),
    [(0, 0.3, None), (0, 0.5, 0), (6, 0.3, 0), (11, 0.3, 0)],
)
def test_renewable_edf_waits_only_below_threshold_and_outside_urgency_margin(
    time, availability, expected_server,
):
    request = Job(1, 20, 2, deadline=10, work_required=2).scheduler_request()
    state = SchedulingState(time, availability, (Server(0),))
    scheduler = EarliestDeadlineFirstScheduler(renewable_threshold=0.5, urgency_margin=4)

    decision = scheduler.decide((request,), state)

    assert decision.job_id == 1
    assert decision.server_id == expected_server


def test_flat_profile_at_threshold_preserves_the_edf_schedule():
    jobs = [
        Job(1, 20, 2, deadline=10, work_required=1),
        Job(2, 35, 2, deadline=4, work_required=2),
    ]
    profile = RenewableEnergyModel(constant_availability=0.5)
    immediate = Simulation(
        DataCenter([Server(0), Server(1)]), EarliestDeadlineFirstScheduler(), jobs,
        profile, EnergyModel(), horizon=11,
    ).run()
    renewable_aware = Simulation(
        DataCenter([Server(0), Server(1)]),
        EarliestDeadlineFirstScheduler(renewable_threshold=0.5, urgency_margin=4),
        jobs, profile, EnergyModel(), horizon=11,
    ).run()

    assert renewable_aware == immediate
    assert renewable_aware["deferral_steps"] == 0
