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
        assert job1._work_required == job2._work_required
        assert job1.arrival_time == job2.arrival_time
        assert job1.deadline == job2.deadline
        assert job1.job_type == job2.job_type

    print("\nJob generator test passed.")


def test_service_budget_is_independent_of_work_at_the_reference_rate():
    jobs = generate_jobs(num_jobs=200, seed=42)

    assert any(job.deadline < job._work_required for job in jobs)
    assert all(job.execution_time is None for job in jobs)


def test_arrivals_can_be_staggered_or_simultaneous():
    assert [job.arrival_time for job in generate_jobs(3, seed=42)] == [0, 1, 2]
    jobs = generate_jobs(3, seed=42, arrival_interval=0)
    assert [job.arrival_time for job in jobs] == [0, 0, 0]


def test_deadline_offset_preserves_the_rest_of_a_seeded_workload():
    tight = generate_jobs(10, seed=42)
    relaxed = generate_jobs(10, seed=42, deadline_offset=20)

    for original, shifted in zip(tight, relaxed):
        assert original.arrival_time == shifted.arrival_time
        assert original.cpu_required == shifted.cpu_required
        assert original.memory_required == shifted.memory_required
        assert original._work_required == shifted._work_required
        assert shifted.deadline - original.deadline == 20


if __name__ == "__main__":
    test_job_generator()
