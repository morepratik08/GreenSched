class Server:
    def __init__(self, server_id, cpu_capacity=100, memory_capacity=16):
        self.server_id = server_id

        # Total resources available
        self.cpu_capacity = cpu_capacity
        self.memory_capacity = memory_capacity

        # Currently used resources
        self.cpu_used = 0
        self.memory_used = 0

        # Jobs currently assigned to this server
        self.running_jobs = []

    def get_cpu_utilization(self):
        """Return current CPU utilization as a percentage."""
        return (self.cpu_used / self.cpu_capacity) * 100

    def get_memory_utilization(self):
        """Return current memory utilization as a percentage."""
        return (self.memory_used / self.memory_capacity) * 100

    def can_accept_job(self, cpu_required, memory_required):
        """Check whether the server has enough resources for a job."""
        return (
            self.cpu_used + cpu_required <= self.cpu_capacity
            and
            self.memory_used + memory_required <= self.memory_capacity
        )

    def assign_job(self, job):
        """Assign a job to this server."""
        if not self.can_accept_job(
            job.cpu_required,
            job.memory_required
        ):
            return False

        self.cpu_used += job.cpu_required
        self.memory_used += job.memory_required
        self.running_jobs.append(job)

        return True

    def __str__(self):
        return (
            f"Server {self.server_id} | "
            f"CPU: {self.cpu_used}/{self.cpu_capacity} "
            f"({self.get_cpu_utilization():.1f}%) | "
            f"Memory: {self.memory_used}/{self.memory_capacity} GB "
            f"({self.get_memory_utilization():.1f}%)"
        )