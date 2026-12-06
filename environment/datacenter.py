from dataclasses import dataclass
from math import inf, isfinite

from environment.job import Job
from environment.server import Server


@dataclass
class RunningJob:
    job: Job
    server: Server
    start_time: float
    remaining_work: float


class DataCenter:
    def __init__(self, servers, *, service_rate=None):
        self.servers = list(servers)
        self.current_time = 0.0
        self.completed_jobs = []
        self.rejected_jobs = []
        self._running = {}
        self._completion_records = []
        self._service_rate = service_rate

    @property
    def running_jobs(self):
        return [running.job for running in self._running.values()]

    def get_server(self, server_id):
        for server in self.servers:
            if server.server_id == server_id:
                return server
        raise ValueError(f"Server {server_id} not found")

    def get_servers(self):
        return self.servers

    def assign_job(self, job, server_id):
        server = self.get_server(server_id)
        if job.arrival_time > self.current_time or job.job_id in self._running:
            return False
        if not server.assign_job(job):
            self.rejected_jobs.append(job)
            return False

        self._running[job.job_id] = RunningJob(
            job, server, self.current_time, job._work_required,
        )
        return True

    def _get_service_rate(self, running):
        if self._service_rate is None:
            return 1.0
        rate = self._service_rate(running.job, running.server, self.current_time)
        if not isfinite(rate) or rate < 0:
            raise ValueError("Service rate must be finite and non-negative")
        return rate

    def advance_time(self, seconds, *, on_interval=None):
        """Advance job progress, splitting the interval when a job completes.

        The optional callback observes resource use before each segment elapses.
        A custom service rate is held constant within each segment.
        """
        if not isfinite(seconds) or seconds < 0:
            raise ValueError("seconds must be finite and non-negative")

        end_time = self.current_time + seconds
        completed_now = []
        while self.current_time < end_time:
            rates = {
                job_id: self._get_service_rate(running)
                for job_id, running in self._running.items()
            }
            finish_after = {}
            for job_id, running in self._running.items():
                rate = rates[job_id]
                if running.remaining_work == 0:
                    finish_after[job_id] = 0.0
                elif rate > 0:
                    finish_after[job_id] = running.remaining_work / rate

            time_left = end_time - self.current_time
            duration = min(time_left, min(finish_after.values(), default=inf))
            if on_interval is not None and duration > 0:
                on_interval(duration)
            self.current_time = end_time if duration == time_left else self.current_time + duration

            for job_id, running in list(self._running.items()):
                if finish_after.get(job_id, inf) <= duration:
                    self._complete_job(running)
                    completed_now.append(running.job)
                else:
                    running.remaining_work = max(0.0, running.remaining_work - rates[job_id] * duration)

        return completed_now

    def _complete_job(self, running):
        job, server = running.job, running.server
        server.running_jobs.remove(job)
        server.cpu_used = max(0, server.cpu_used - job.cpu_required)
        server.memory_used = max(0, server.memory_used - job.memory_required)
        self.completed_jobs.append(job)
        self._completion_records.append({
            "job_id": job.job_id,
            "server_id": server.server_id,
            "arrival_time": job.arrival_time,
            "start_time": running.start_time,
            "completion_time": self.current_time,
            "runtime": self.current_time - running.start_time,
            "queue_delay": running.start_time - job.arrival_time,
            "deadline": job.deadline,
            "absolute_deadline": job.absolute_deadline,
            "deadline_violated": self.current_time > job.absolute_deadline,
        })
        del self._running[job.job_id]

    def get_state(self):
        return {
            "current_time": self.current_time,
            "servers": [
                {
                    "server_id": server.server_id,
                    "cpu_utilization": server.get_cpu_utilization(),
                    "memory_utilization": server.get_memory_utilization(),
                    "running_jobs": [job.job_id for job in server.running_jobs],
                }
                for server in self.servers
            ],
            "running_jobs": list(self._running),
            "completed_jobs": [job.job_id for job in self.completed_jobs],
            "rejected_jobs": [job.job_id for job in self.rejected_jobs],
        }

    def get_completion_records(self):
        return self._completion_records
