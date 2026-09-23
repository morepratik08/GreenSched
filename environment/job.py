class Job:
    def __init__(
        self,
        job_id,
        cpu_required,
        memory_required,
        execution_time,
        deadline,
        job_type
    ):
        self.job_id = job_id
        self.cpu_required = cpu_required
        self.memory_required = memory_required
        self.execution_time = execution_time
        self.deadline = deadline
        self.job_type = job_type

    def __str__(self):
        return (
            f"Job {self.job_id} | "
            f"CPU: {self.cpu_required} | "
            f"Memory: {self.memory_required} GB | "
            f"Execution: {self.execution_time}s | "
            f"Deadline: {self.deadline}s | "
            f"Type: {self.job_type}"
        )