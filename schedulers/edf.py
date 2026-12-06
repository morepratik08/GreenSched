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
        ordered = sorted(requests, key=lambda job: (job.absolute_deadline, job.arrival_time, job.job_id))
        for request in ordered:
            server_id = self.schedule(request, state)
            if server_id is None:
                continue

            time_until_deadline = request.absolute_deadline - state.current_time
            if (
                self.renewable_threshold is not None
                and state.renewable_availability < self.renewable_threshold
                and time_until_deadline > self.urgency_margin
            ):
                return SchedulingDecision(request.job_id, None)
            return SchedulingDecision(request.job_id, server_id)
        return None
