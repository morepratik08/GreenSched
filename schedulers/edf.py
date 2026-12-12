from math import isfinite

from schedulers.base import SchedulingDecision
from schedulers.greedy import GreedyLeastLoadedScheduler


class EarliestDeadlineFirstScheduler(GreedyLeastLoadedScheduler):
    """Select the earliest-deadline feasible job and place it on the least loaded server."""

    def __init__(self, *, renewable_threshold=None, urgency_margin=0):
        if renewable_threshold is not None and not 0 <= renewable_threshold <= 1:
            raise ValueError("renewable_threshold must be between 0 and 1")
        if not isfinite(urgency_margin) or urgency_margin < 0:
            raise ValueError("urgency_margin must be finite and non-negative")
        self.renewable_threshold = renewable_threshold
        self.urgency_margin = urgency_margin

    def decide(self, requests, state):
        ordered = sorted(requests, key=lambda job: (
            state.parallel_dispatch and job.absolute_deadline <= state.current_time,
            job.absolute_deadline, job.arrival_time, job.job_id,
        ))
        for request in ordered:
            server_id = self._select_server(request, state)
            if server_id is None:
                continue

            if (
                self.renewable_threshold is not None
                and state.renewable_availability < self.renewable_threshold
                and self.can_wait(request, state, server_id)
            ):
                return SchedulingDecision(request.job_id, None)
            return SchedulingDecision(request.job_id, server_id)
        return None

    def can_wait(self, request, state, server_id):
        time_until_deadline = request.absolute_deadline - state.current_time
        if time_until_deadline <= self.urgency_margin:
            return False
        if state.parallel_dispatch and (
            state.renewable_outlook <= state.renewable_availability + 1e-9
            or state.queue_size > len(state.servers)
            or state.current_time - request.arrival_time >= 10
        ):
            return False
        if state.estimate_runtime is None:
            return True
        server = next(server for server in state.get_servers() if server.server_id == server_id)
        runtime = state.estimate_runtime(request, server)
        safety_factor = 1.25 if state.parallel_dispatch else 1.0
        return runtime is not None and time_until_deadline >= runtime * safety_factor + state.dispatch_interval

    def _select_server(self, request, state):
        if not state.parallel_dispatch or state.estimate_runtime is None or request.input_units is None:
            return self.schedule(request, state)
        candidates = []
        for server in state.get_servers():
            if server.can_accept_job(request.cpu_required, request.memory_required):
                runtime = state.estimate_runtime(request, server)
                if runtime is not None:
                    candidates.append((runtime, server.server_id))
        return min(candidates)[1] if candidates else self.schedule(request, state)
