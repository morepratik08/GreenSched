from environment.server import Server
from environment.job import Job


# Create a server
server = Server(1)

print("========== BEFORE JOB ASSIGNMENT ==========")
print(server)


# Create a job
job = Job(
    job_id=1,
    cpu_required=20,
    memory_required=4,
    execution_time=5,
    deadline=10,
    job_type="compute"
)

print("\n========== JOB ==========")
print(job)


# Check whether the server can accept the job
can_accept = server.can_accept_job(
    job.cpu_required,
    job.memory_required
)

print("\nCan server accept job?", can_accept)

large_job = Job(
    job_id=2,
    cpu_required=90,
    memory_required=8,
    execution_time=10,
    deadline=20,
    job_type="batch"
)

print("\n========== LARGE JOB TEST ==========")
print(large_job)

can_accept_large_job = server.can_accept_job(
    large_job.cpu_required,
    large_job.memory_required
)

print("\nCan server accept large job?", can_accept_large_job)


# Assign the job
if can_accept:
    server.assign_job(job)
    print("\nJob successfully assigned!")
else:
    print("\nJob cannot be assigned!")


# Display updated server
print("\n========== AFTER JOB ASSIGNMENT ==========")
print(server)

print("\nRunning jobs:")
for running_job in server.running_jobs:
    print(running_job)