from environment.server import Server
from environment.job import Job
from environment.datacenter import DataCenter

from schedulers.round_robin import RoundRobinScheduler
from schedulers.greedy import GreedyLeastLoadedScheduler


def create_datacenter():

    servers = [
        Server(1, cpu_capacity=100, memory_capacity=16),
        Server(2, cpu_capacity=100, memory_capacity=16),
        Server(3, cpu_capacity=100, memory_capacity=16)
    ]

    return DataCenter(servers)


def create_job(job_id):

    return Job(
        job_id=job_id,
        cpu_required=20,
        memory_required=2,
        execution_time=10,
        deadline=30,
        job_type="CPU"
    )


def test_round_robin():

    data_center = create_datacenter()
    scheduler = RoundRobinScheduler()

    print("\nRound Robin:")

    for i in range(6):

        job = create_job(i)

        server_id = scheduler.schedule(
            job,
            data_center
        )

        print(
            f"Job {job.job_id} -> Server {server_id}"
        )

        assert server_id in [1, 2, 3]

        # DataCenter performs the actual assignment
        assert data_center.assign_job(
            job,
            server_id
        ) is True


def test_greedy():

    data_center = create_datacenter()
    scheduler = GreedyLeastLoadedScheduler()

    # Pre-load Server 1
    existing_job = create_job(100)

    assert data_center.assign_job(
        existing_job,
        1
    ) is True

    new_job = create_job(101)

    server_id = scheduler.schedule(
        new_job,
        data_center
    )

    print("\nGreedy:")
    print(
        f"Job {new_job.job_id} -> Server {server_id}"
    )

    assert server_id in [2, 3]

    assert data_center.assign_job(
        new_job,
        server_id
    ) is True


def test_no_feasible_server():

    data_center = DataCenter([
        Server(
            1,
            cpu_capacity=20,
            memory_capacity=4
        )
    ])

    scheduler = GreedyLeastLoadedScheduler()

    oversized_job = Job(
        job_id=999,
        cpu_required=50,
        memory_required=8,
        execution_time=10,
        deadline=20,
        job_type="CPU"
    )

    server_id = scheduler.schedule(
        oversized_job,
        data_center
    )

    print("\nNo feasible server:")
    print("Returned:", server_id)

    assert server_id is None


if __name__ == "__main__":

    test_round_robin()
    test_greedy()
    test_no_feasible_server()

    print("\nAll scheduler tests passed.")