from dataclasses import dataclass
from math import inf, isfinite

from environment.job import Job, after_deadline
from environment.runtime_model import RuntimeEstimate
from environment.server import Server


@dataclass
class RunningJob:
    job: Job
    server: Server
    start_time: float
    remaining_work: float
    runtime_estimate: RuntimeEstimate | None = None


class DataCenter:
    def __init__(self, servers, *, service_rate=None, runtime_model=None):
        if service_rate is not None and runtime_model is not None:
            raise ValueError("A runtime model supplies its own service rate")
        self.servers = list(servers)
        self._servers_by_id = {server.server_id: server for server in self.servers}
        if len(self._servers_by_id) != len(self.servers):
            raise ValueError("Server IDs must be unique")
        self.current_time = 0.0
        self.completed_jobs = []
        self.rejected_jobs = []
        self._running = {}
        self._completion_records = []
        self._service_rate = service_rate
        self.runtime_model = runtime_model

    @property
    def running_jobs(self):
        return [running.job for running in self._running.values()]

    def get_server(self, server_id):
        try:
            return self._servers_by_id[server_id]
        except KeyError as error:
            raise ValueError(f"Server {server_id} not found") from error

    def get_servers(self):
        return self.servers

    def assign_job(self, job, server_id):
        server = self.get_server(server_id)
        if job.arrival_time > self.current_time or job.job_id in self._running:
            return False
        if not server.assign_job(job):
            self.rejected_jobs.append(job)
            return False

        estimate = self.runtime_model.estimate(job, server) if self.runtime_model is not None else None
        self._running[job.job_id] = RunningJob(job, server, self.current_time, job._work_required, estimate)
        return True

    def _get_service_rate(self, running):
        if running.runtime_estimate is not None:
            rate = self.runtime_model.processing_rate(running.job, running.server)
        elif self._service_rate is None:
            return 1.0
        else:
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
                finished = not after_deadline(finish_after.get(job_id, inf), duration)
                work_done = running.remaining_work if finished else rates[job_id] * duration
                running.remaining_work = max(0.0, running.remaining_work - work_done)
                if running.runtime_estimate is not None and duration > 0:
                    job = running.job
                    inputs_done = work_done / job._work_required * job.input_units
                    self.runtime_model.observe_progress(
                        job, running.server, running.runtime_estimate,
                        processed_inputs=inputs_done, elapsed_seconds=duration, modeled_rate=rates[job_id],
                    )
                    prediction = running.runtime_estimate
                    if not finished and prediction.first_revised_seconds is None:
                        remaining = prediction.remaining_seconds
                        if remaining is not None:
                            prediction.first_revised_seconds = self.current_time - running.start_time + remaining
                if finished:
                    self._complete_job(running)
                    completed_now.append(running.job)

        return completed_now

    def _complete_job(self, running):
        job, server = running.job, running.server
        server.running_jobs.remove(job)
        server.cpu_used = max(0, server.cpu_used - job.cpu_required)
        server.memory_used = max(0, server.memory_used - job.memory_required)
        self.completed_jobs.append(job)
        record = {
            "job_id": job.job_id,
            "server_id": server.server_id,
            "arrival_time": job.arrival_time,
            "start_time": running.start_time,
            "completion_time": self.current_time,
            "runtime": self.current_time - running.start_time,
            "queue_delay": running.start_time - job.arrival_time,
            "deadline": job.deadline,
            "absolute_deadline": job.absolute_deadline,
            "deadline_violated": after_deadline(self.current_time, job.absolute_deadline),
        }
        if running.runtime_estimate is not None:
            record["estimated_runtime_at_start"] = running.runtime_estimate.initial_seconds
            record["modeled_runtime_at_start"] = running.runtime_estimate.modeled_seconds
            record["first_revised_runtime"] = running.runtime_estimate.first_revised_seconds
        self._completion_records.append(record)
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

    def get_running_starts(self):
        return {
            job_id: (running.server.server_id, running.start_time)
            for job_id, running in self._running.items()
        }

    def get_running_runtime_estimates(self):
        return [
            {
                "job_id": running.job.job_id,
                "server_id": running.server.server_id,
                "estimated_input_rate": running.runtime_estimate.rate,
                "estimated_remaining_time": running.runtime_estimate.remaining_seconds,
            }
            for running in self._running.values()
            if running.runtime_estimate is not None
        ]
