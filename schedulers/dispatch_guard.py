from dataclasses import dataclass
from math import isfinite

from environment.job import JobRequest


@dataclass(frozen=True)
class DispatchGuard:
    """Bound deliberate waiting for the current feasible EDF candidate."""

    urgency_margin_s: float = 18.0
    max_queue_age_s: float = 10.0

    def __post_init__(self):
        for name in ("urgency_margin_s", "max_queue_age_s"):
            value = getattr(self, name)
            if not isfinite(value) or value < 0:
                raise ValueError(f"{name} must be finite and non-negative")

    def override_reason(self, request: JobRequest, current_time: float) -> str | None:
        if request.absolute_deadline - current_time <= self.urgency_margin_s:
            return "deadline"
        if current_time - request.arrival_time >= self.max_queue_age_s:
            return "queue_age"
        return None
