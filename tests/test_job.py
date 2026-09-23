from environment.job import Job


job = Job(
    job_id=1,
    cpu_required=20,
    memory_required=4,
    execution_time=5,
    deadline=10,
    job_type="compute"
)

print("Created job:")
print(job)