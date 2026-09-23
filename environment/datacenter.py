class DataCenter:

    def __init__(self, servers):
        self.servers = servers

        # Simulation clock in seconds
        self.current_time = 0.0

        # Job tracking
        self.running_jobs = []
        self.completed_jobs = []
        self.rejected_jobs = []

        # Internal execution tracking
        self._job_remaining_time = {}
        self._job_start_time = {}
        self._job_server = {}

        # Completion information
        self._completion_records = []

    def get_server(self, server_id):
        """Return the server with the given server ID."""
        for server in self.servers:
            if server.server_id == server_id:
                return server

        raise ValueError(f"Server {server_id} not found")

    def get_servers(self):
        """Return the list of servers."""
        return self.servers

    def assign_job(self, job, server_id):
        """
        Assign a job to the specified server.

        Returns:
            True  -> assignment successful
            False -> assignment failed
        """

        server = self.get_server(server_id)

        # Server performs the authoritative capacity check
        if not server.assign_job(job):
            self.rejected_jobs.append(job)
            return False

        # Track the running job
        self.running_jobs.append(job)

        # Store remaining execution time
        self._job_remaining_time[job.job_id] = job.execution_time

        # Store actual simulation time when job started
        self._job_start_time[job.job_id] = self.current_time

        # Store server running the job
        self._job_server[job.job_id] = server_id

        return True

    def advance_time(self, seconds):
        """
        Advance simulation time by the specified number of seconds.

        Running jobs progress during this period.
        Jobs that finish during this interval release their resources.
        """

        if seconds < 0:
            raise ValueError("seconds cannot be negative")

        if seconds == 0:
            return []

        # Beginning of the current simulation interval.
        interval_start_time = self.current_time

        # Advance global simulation clock.
        self.current_time += seconds

        completed_now = []

        # Use a copy because running_jobs can change during iteration.
        for job in list(self.running_jobs):

            remaining_time = self._job_remaining_time[job.job_id]

            if remaining_time <= seconds:
                # ---------------------------------------------------------
                # Job completes during this interval
                # ---------------------------------------------------------

                completion_time = (
                    interval_start_time + remaining_time
                )

                server_id = self._job_server[job.job_id]
                server = self.get_server(server_id)

                # Release resources.
                if job in server.running_jobs:
                    server.running_jobs.remove(job)

                server.cpu_used -= job.cpu_required
                server.memory_used -= job.memory_required

                # Protect against floating-point negative values.
                server.cpu_used = max(0, server.cpu_used)
                server.memory_used = max(0, server.memory_used)

                # Move job from running to completed.
                self.running_jobs.remove(job)
                self.completed_jobs.append(job)

                # Actual time when the job started.
                job_start_time = self._job_start_time[job.job_id]

                # Job generator defines deadline relative to job start.
                absolute_deadline = (
                    job_start_time + job.deadline
                )

                # Store completion information.
                self._completion_records.append({
                    "job_id": job.job_id,
                    "server_id": server_id,
                    "start_time": job_start_time,
                    "completion_time": completion_time,
                    "deadline": job.deadline,
                    "absolute_deadline": absolute_deadline,
                    "deadline_violated": (
                        completion_time > absolute_deadline
                    )
                })

                completed_now.append(job)

                # Remove internal tracking.
                del self._job_remaining_time[job.job_id]
                del self._job_start_time[job.job_id]
                del self._job_server[job.job_id]

            else:
                # ---------------------------------------------------------
                # Job is still running
                # ---------------------------------------------------------

                self._job_remaining_time[job.job_id] -= seconds

        return completed_now

    def get_state(self):
        """
        Return the current structured state of the DataCenter.
        """

        return {
            "current_time": self.current_time,

            "servers": [
                {
                    "server_id": server.server_id,
                    "cpu_utilization": server.get_cpu_utilization(),
                    "memory_utilization": server.get_memory_utilization(),
                    "running_jobs": [
                        job.job_id
                        for job in server.running_jobs
                    ]
                }
                for server in self.servers
            ],

            "running_jobs": [
                job.job_id
                for job in self.running_jobs
            ],

            "completed_jobs": [
                job.job_id
                for job in self.completed_jobs
            ],

            "rejected_jobs": [
                job.job_id
                for job in self.rejected_jobs
            ]
        }

    def get_completion_records(self):
        """
        Return completion information for completed jobs.
        """

        return self._completion_records