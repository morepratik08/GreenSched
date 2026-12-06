import random
from math import isfinite

from environment.job import Job


def generate_jobs(num_jobs, seed=None, start_job_id=0, *, arrival_interval=1, deadline_offset=0):
    """
    Generate a list of jobs for the GreenSched simulation.

    Parameters:
        num_jobs (int): Number of jobs to generate.
        seed (int | None): Random seed for reproducibility.
        start_job_id (int): Starting ID for generated jobs.
        arrival_interval (float): Seconds between job arrivals.
        deadline_offset (float): Seconds added to every sampled service budget.

    Returns:
        list[Job]: Generated Job objects.
    """

    if num_jobs < 0:
        raise ValueError("num_jobs cannot be negative")
    if not isfinite(arrival_interval) or arrival_interval < 0:
        raise ValueError("arrival_interval must be finite and non-negative")
    if not isfinite(deadline_offset) or deadline_offset < -7:
        raise ValueError("deadline_offset must be finite and keep all deadlines non-negative")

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

        work_required = rng.randint(2, 15)

        # Draw the service budget independently of the amount of work.
        deadline = rng.randint(7, 35) + deadline_offset

        job_type = rng.choice(job_types)

        job = Job(
            job_id=job_id,
            cpu_required=cpu_required,
            memory_required=memory_required,
            work_required=work_required,
            arrival_time=i * arrival_interval,
            deadline=deadline,
            job_type=job_type
        )

        jobs.append(job)

    return jobs
