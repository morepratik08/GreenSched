import random

from environment.job import Job


def generate_jobs(num_jobs, seed=None, start_job_id=0):
    """
    Generate a list of jobs for the GreenSched simulation.

    Parameters:
        num_jobs (int): Number of jobs to generate.
        seed (int | None): Random seed for reproducibility.
        start_job_id (int): Starting ID for generated jobs.

    Returns:
        list[Job]: Generated Job objects.
    """

    if num_jobs < 0:
        raise ValueError("num_jobs cannot be negative")

    rng = random.Random(seed)

    job_types = [
        "CPU",
        "Memory",
        "Balanced"
    ]

    jobs = []

    for i in range(num_jobs):

        job_id = start_job_id + i

        cpu_required = rng.randint(10, 80)
        memory_required = rng.randint(1, 8)

        execution_time = rng.randint(2, 15)

        # Deadline is generated relative to execution time
        deadline = execution_time + rng.randint(5, 20)

        job_type = rng.choice(job_types)

        job = Job(
            job_id=job_id,
            cpu_required=cpu_required,
            memory_required=memory_required,
            execution_time=execution_time,
            deadline=deadline,
            job_type=job_type
        )

        jobs.append(job)

    return jobs