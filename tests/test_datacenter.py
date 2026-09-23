from environment.server import Server
from environment.job import Job
from environment.datacenter import DataCenter


def test_datacenter():

    # Create servers
    servers = [
        Server(1, cpu_capacity=100, memory_capacity=16),
        Server(2, cpu_capacity=100, memory_capacity=16)
    ]

    # Create DataCenter
    data_center = DataCenter(servers)

    print("\nInitial DataCenter state:")
    print(data_center.get_state())

    # Create jobs
    job1 = Job(
        job_id=1,
        cpu_required=30,
        memory_required=4,
        execution_time=10,
        deadline=20,
        job_type="CPU"
    )

    job2 = Job(
        job_id=2,
        cpu_required=40,
        memory_required=6,
        execution_time=5,
        deadline=15,
        job_type="Memory"
    )

    # Assign jobs
    result1 = data_center.assign_job(job1, 1)
    result2 = data_center.assign_job(job2, 2)

    print("\nJob 1 assigned:", result1)
    print("Job 2 assigned:", result2)

    print("\nState after assignment:")
    print(data_center.get_state())

    # Advance simulation
    completed = data_center.advance_time(5)

    print("\nAfter 5 seconds:")
    print("Completed jobs:", [job.job_id for job in completed])
    print(data_center.get_state())

    # Advance another 5 seconds
    completed = data_center.advance_time(5)

    print("\nAfter another 5 seconds:")
    print("Completed jobs:", [job.job_id for job in completed])
    print(data_center.get_state())

    print("\nCompletion records:")
    for record in data_center.get_completion_records():
        print(record)


if __name__ == "__main__":
    test_datacenter()