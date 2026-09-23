from simulation.job_generator import generate_jobs


def test_job_generator():

    jobs = generate_jobs(
        num_jobs=5,
        seed=42,
        start_job_id=100
    )

    print("\nGenerated Jobs:")

    for job in jobs:
        print(job)

    # Basic checks
    assert len(jobs) == 5

    assert jobs[0].job_id == 100
    assert jobs[1].job_id == 101

    # Check reproducibility
    jobs_again = generate_jobs(
        num_jobs=5,
        seed=42,
        start_job_id=100
    )

    for job1, job2 in zip(jobs, jobs_again):
        assert job1.job_id == job2.job_id
        assert job1.cpu_required == job2.cpu_required
        assert job1.memory_required == job2.memory_required
        assert job1.execution_time == job2.execution_time
        assert job1.deadline == job2.deadline
        assert job1.job_type == job2.job_type

    print("\nJob generator test passed.")


if __name__ == "__main__":
    test_job_generator()