from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from math import ceil, isfinite

from environment.job import JobRequest, after_deadline
from environment.server import Server, within_capacity


TIME_STEP = 1.0


@dataclass(frozen=True)
class SchedulingState:
    """Resource snapshots and public job information for placement policies."""

    current_time: float
    renewable_availability: float
    servers: tuple[Server, ...]
    estimate_runtime: Callable[[JobRequest, Server], float | None] | None = None
    dispatch_interval: float = TIME_STEP
    parallel_dispatch: bool = False
    renewable_outlook: float | None = None
    queue_size: int = 0

    def get_servers(self):
        return self.servers


class Simulation:
    """Shared scheduler loop with one dispatch decision per second."""

    def __init__(self, data_center, scheduler, jobs, renewable_model, energy_model, *, horizon=None,
                 parallel_dispatch=False, scheduler_uses_estimates=True):
        self.data_center = data_center
        self.scheduler = scheduler
        self.jobs = list(jobs)
        self.renewable_model = renewable_model
        self.energy_model = energy_model
        self.parallel_dispatch = parallel_dispatch
        self.scheduler_uses_estimates = scheduler_uses_estimates
        if len({job.job_id for job in self.jobs}) != len(self.jobs):
            raise ValueError("Job IDs must be unique within a workload")

        if horizon is None:
            last_arrival = max((job.arrival_time for job in self.jobs), default=0)
            largest_budget = max((job.deadline for job in self.jobs), default=0)
            horizon = last_arrival + largest_budget + len(self.jobs)
        if not isfinite(horizon) or horizon < 0:
            raise ValueError("horizon must be finite and non-negative")
        self.horizon = horizon

        self._upcoming = deque(sorted(self.jobs, key=lambda job: job.arrival_time))
        self._deadlines = deque(sorted(self.jobs, key=lambda job: job.absolute_deadline))
        self._pending = {}
        self._rejected_ids = set()
        self._completion_times = {}
        self._missed_deadlines = set()
        self._deferral_steps = 0
        self._total_energy = 0.0
        self._renewable_energy = 0.0
        self._active_seconds = 0.0
        self._active_energy = 0.0
        self._active_grid_energy = 0.0
        self._cpu_utilization_seconds = {}
        self._memory_utilization_seconds = {}
        self._release_arrivals()
        if self.finished:
            self._record_deadlines()

    @property
    def current_time(self):
        return self.data_center.current_time

    @property
    def renewable_availability(self):
        return self.renewable_model.get_renewable_availability(self.current_time)

    @property
    def current_request(self):
        job = next(iter(self._pending.values()), None)
        return job.scheduler_request() if job is not None else None

    def pending_request(self, job_id):
        return self._pending[job_id].scheduler_request()

    def queue_summary(self):
        oldest = next(iter(self._pending.values()), None)
        oldest_age = self.current_time - oldest.arrival_time if oldest is not None else 0.0
        return len(self._pending), oldest_age

    @property
    def finished(self):
        return self.current_time >= self.horizon

    @property
    def has_unfinished_jobs(self):
        return bool(self._upcoming or self._pending or self.data_center.running_jobs)

    def _release_arrivals(self):
        while self._upcoming and self._upcoming[0].arrival_time <= self.current_time:
            if (self.parallel_dispatch and self.finished
                    and self._upcoming[0].arrival_time >= self.horizon):
                break
            job = self._upcoming.popleft()
            fits_empty_server = any(
                within_capacity(job.cpu_required, server.cpu_capacity)
                and within_capacity(job.memory_required, server.memory_capacity)
                for server in self.data_center.get_servers()
            )
            if fits_empty_server:
                self._pending[job.job_id] = job
            else:
                self._rejected_ids.add(job.job_id)
                self.data_center.rejected_jobs.append(job)

    def _record_deadlines(self):
        missed_now = []
        while self._deadlines and self._deadlines[0].absolute_deadline <= self.current_time:
            job = self._deadlines.popleft()
            if job.job_id in self._rejected_ids or (self.parallel_dispatch and job.arrival_time >= self.horizon):
                continue
            finish_time = self._completion_times.get(job.job_id)
            if finish_time is None or after_deadline(finish_time, job.absolute_deadline):
                self._missed_deadlines.add(job.job_id)
                missed_now.append(job.job_id)
        return missed_now

    def _charge_energy(self, duration, renewable_fraction):
        servers = self.data_center.get_servers()
        energy = self.energy_model.calculate_total_energy(servers, duration)
        renewable = self.renewable_model.supplied_energy(energy, duration, renewable_fraction)
        self._total_energy += energy
        self._renewable_energy += renewable
        if any(server.running_jobs for server in servers):
            self._active_seconds += duration
            self._active_energy += energy
            self._active_grid_energy += energy - renewable
        for server in servers:
            server_id = server.server_id
            self._cpu_utilization_seconds[server_id] = (
                self._cpu_utilization_seconds.get(server_id, 0.0)
                + server.get_cpu_utilization() * duration
            )
            self._memory_utilization_seconds[server_id] = (
                self._memory_utilization_seconds.get(server_id, 0.0)
                + server.get_memory_utilization() * duration
            )

    def _dispatch(self, server_id, job_id):
        if job_id is None:
            job = next(iter(self._pending.values()), None)
        else:
            if job_id not in self._pending:
                raise ValueError(f"Job {job_id} is not in the pending queue")
            job = self._pending[job_id]
            if server_id is None:
                self._deferral_steps += 1
        assigned = False
        valid_action = True
        if job is not None and server_id is not None:
            server = self.data_center.get_server(server_id)
            valid_action = server.can_accept_job(job.cpu_required, job.memory_required)
            if valid_action:
                assigned = self.data_center.assign_job(job, server_id)
                if assigned:
                    del self._pending[job.job_id]
        return valid_action, assigned

    def step(self, server_id=None, *, job_id=None):
        """Place the selected job (by default the FIFO head), or wait."""
        if self.finished:
            raise RuntimeError("The simulation has reached its evaluation horizon")
        valid_action, assigned = self._dispatch(server_id, job_id)

        availability = self.renewable_availability
        previous_total, previous_renewable = self._total_energy, self._renewable_energy
        duration = min(TIME_STEP, self.horizon - self.current_time)
        records = self.data_center.get_completion_records()
        previous_completions = len(records)
        self.data_center.advance_time(
            duration,
            on_interval=lambda seconds: self._charge_energy(seconds, availability),
        )
        completed = records[previous_completions:]
        self._completion_times.update(
            (record["job_id"], record["completion_time"]) for record in completed
        )
        self._release_arrivals()
        missed_now = self._record_deadlines()

        step_energy = self._total_energy - previous_total
        step_renewable = self._renewable_energy - previous_renewable
        outstanding_ids = set(self._pending)
        outstanding_ids.update(job.job_id for job in self.data_center.running_jobs)
        info = {
            "valid_action": valid_action,
            "assignment_success": assigned,
            "simulation_time_step": duration,
            "energy_kwh": step_energy,
            "renewable_energy_kwh": step_renewable,
            "grid_energy_kwh": step_energy - step_renewable,
            "renewable_availability": availability,
            "completed_jobs": len(completed),
            "completed_job_records": completed,
            "deadline_violations": len(missed_now),
            "missed_deadline_job_ids": missed_now,
            "overdue_job_ids": sorted(self._missed_deadlines & outstanding_ids),
        }
        if assigned:
            info["assigned_server"] = server_id
        return info

    def _scheduler_state(self):
        snapshots = []
        for server in self.data_center.get_servers():
            snapshot = Server(server.server_id, server.cpu_capacity, server.memory_capacity)
            snapshot.cpu_used = server.cpu_used
            snapshot.memory_used = server.memory_used
            snapshot.running_jobs = [job.scheduler_request() for job in server.running_jobs]
            snapshots.append(snapshot)
        runtime_model = self.data_center.runtime_model
        estimate_runtime = (runtime_model.estimate_runtime
                            if runtime_model is not None and self.scheduler_uses_estimates else None)
        outlook = None
        if self.parallel_dispatch:
            outlook = max(
                self.renewable_model.get_renewable_availability(min(self.horizon, self.current_time + offset))
                for offset in range(1, 11)
            )
        return SchedulingState(
            self.current_time, self.renewable_availability, tuple(snapshots), estimate_runtime,
            parallel_dispatch=self.parallel_dispatch, renewable_outlook=outlook, queue_size=len(self._pending),
        )

    def scheduler_decision(self, scheduler, *, excluded=()):
        requests = tuple(job.scheduler_request() for key, job in self._pending.items() if key not in excluded)
        return scheduler.decide(requests, self._scheduler_state()) if requests else None

    def run(self, *, check_budget=None):
        """Run a heuristic through the same step loop used by Gymnasium."""
        while not self.finished:
            if check_budget is not None:
                check_budget()
            if self.parallel_dispatch:
                deferred = set()
                while (decision := self.scheduler_decision(self.scheduler, excluded=deferred)) is not None:
                    if check_budget is not None:
                        check_budget()
                    _, assigned = self._dispatch(decision.server_id, decision.job_id)
                    if not assigned:
                        deferred.add(decision.job_id)
                self.step()
                continue
            decision = self.scheduler_decision(self.scheduler)
            if decision is None:
                self.step()
            else:
                self.step(decision.server_id, job_id=decision.job_id)
        return self.get_results()

    def _job_records(self, completions):
        completed = {row["job_id"]: row for row in completions}
        starts = self.data_center.get_running_starts()
        upcoming = {job.job_id for job in self._upcoming}
        rows = []
        for job in self.jobs:
            job_id = job.job_id
            resources = {"job_type": job.job_type, "cpu_required": job.cpu_required,
                         "memory_required": job.memory_required}
            if job_id in completed:
                rows.append(completed[job_id] | resources | {"status": "completed"})
                continue
            if job_id in starts:
                status = "running"
            elif job_id in upcoming:
                status = "unreleased"
            elif job_id in self._rejected_ids:
                status = "rejected"
            else:
                status = "queued"
            server_id, start = starts.get(job_id, (None, None))
            rows.append(resources | {
                "job_id": job_id, "status": status, "server_id": server_id, "start_time": start,
                "completion_time": None, "arrival_time": job.arrival_time,
                "absolute_deadline": job.absolute_deadline,
                "deadline_violated": job_id in self._missed_deadlines,
            })
        return rows

    def get_results(self):
        server_utilizations = {}
        for server in self.data_center.get_servers():
            server_id = server.server_id
            server_utilizations[server_id] = {
                "cpu_utilization": self._cpu_utilization_seconds.get(server_id, 0) / self.current_time
                if self.current_time else 0.0,
                "memory_utilization": self._memory_utilization_seconds.get(server_id, 0) / self.current_time
                if self.current_time else 0.0,
            }

        completion_records = self.data_center.get_completion_records()
        running_count = len(self.data_center.running_jobs)
        offered = len(self.jobs) - len(self._upcoming)
        late = sum(record["deadline_violated"] for record in completion_records)
        on_time = len(completion_records) - late
        requested = len(self.jobs)
        requested_rate = on_time / requested if requested else None
        released_rate = on_time / offered if offered else None
        server_count = len(server_utilizations)
        results = {
            "total_jobs": requested if self.parallel_dispatch else offered,
            "requested_jobs": requested,
            "released_jobs": offered,
            "completed_jobs": len(completion_records),
            "on_time_jobs": on_time,
            "on_time_completion_rate": (requested_rate if self.parallel_dispatch else released_rate) or 0.0,
            "late_completed_jobs": late,
            "requested_on_time_rate": requested_rate,
            "released_on_time_rate": released_rate,
            "deadline_violations": len(self._missed_deadlines),
            "rejected_jobs": len(self._rejected_ids),
            "queued_jobs": len(self._pending),
            "running_jobs": running_count,
            "unfinished_jobs": len(self._pending) + running_count,
            "unreleased_jobs": len(self._upcoming),
            "unresolved_jobs": len(self._upcoming) + len(self._pending) + running_count,
            "deferral_steps": self._deferral_steps,
            "completion_records": completion_records.copy(),
            "job_records": self._job_records(completion_records),
            "total_energy_kwh": self._total_energy,
            "renewable_energy_kwh": self._renewable_energy,
            "grid_energy_kwh": self._total_energy - self._renewable_energy,
            "renewable_utilization": self._renewable_energy / self._total_energy
            if self._total_energy else 0.0,
            "simulation_time": self.current_time,
            "horizon": self.horizon,
            "makespan": max(self._completion_times.values(), default=0.0),
            "active_seconds": self._active_seconds,
            "active_energy_kwh": self._active_energy,
            "active_grid_energy_kwh": self._active_grid_energy,
            "active_throughput_jobs_per_s": len(completion_records) / self._active_seconds
            if self._active_seconds else None,
            "server_utilizations": server_utilizations,
            "average_cpu_utilization": sum(row["cpu_utilization"] for row in server_utilizations.values())
            / server_count if server_count else 0.0,
            "average_memory_utilization": sum(row["memory_utilization"] for row in server_utilizations.values())
            / server_count if server_count else 0.0,
        }
        waits = sorted(
            (row["start_time"] if row["start_time"] is not None else self.current_time) - row["arrival_time"]
            for row in results["job_records"] if row["status"] in {"completed", "running", "queued"}
        )
        results["p95_observed_queue_delay_s"] = waits[ceil(0.95 * len(waits)) - 1] if waits else None
        results["censored_queue_delays"] = len(self._pending)
        if self.data_center.runtime_model is not None:
            results["running_runtime_estimates"] = self.data_center.get_running_runtime_estimates()
        return results
