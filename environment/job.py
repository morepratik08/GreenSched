from dataclasses import dataclass
from math import isfinite


DEADLINE_TOLERANCE = 1e-9


def after_deadline(finish, deadline):
    return finish - deadline > DEADLINE_TOLERANCE


@dataclass(frozen=True)
class JobRequest:
    """Information a scheduler can observe before a job starts."""

    job_id: int
    cpu_required: float
    memory_required: float
    arrival_time: float
    absolute_deadline: float
    job_type: str
    input_units: float | None = None


class Job:
    def __init__(
        self,
        job_id,
        cpu_required,
        memory_required,
        execution_time=None,
        deadline=None,
        job_type="Balanced",
        *,
        arrival_time=0,
        work_required=None,
        input_units=None,
    ):
        if work_required is not None and execution_time is not None:
            raise ValueError("Provide work_required or legacy execution_time")

        # Older workloads expressed work as seconds at the reference rate of 1.
        work = execution_time if work_required is None else work_required
        for name, value in (
            ("cpu_required", cpu_required),
            ("memory_required", memory_required),
            ("arrival_time", arrival_time),
            ("deadline", deadline),
        ):
            if value is None or not isfinite(value) or value < 0:
                raise ValueError(f"{name} must be finite and non-negative")
        if work is None or not isfinite(work) or work <= 0:
            raise ValueError("work_required must be finite and positive")
        if input_units is not None and (not isfinite(input_units) or input_units <= 0):
            raise ValueError("input_units must be finite and positive")
        if input_units is not None and cpu_required == 0:
            raise ValueError("Jobs with measured input work require positive CPU capacity")
        if not isfinite(arrival_time + deadline):
            raise ValueError("The absolute deadline must be finite")

        self.job_id = job_id
        self.cpu_required = cpu_required
        self.memory_required = memory_required
        self.execution_time = execution_time
        self.deadline = deadline
        self.job_type = job_type
        self.arrival_time = arrival_time
        self._work_required = work
        self.input_units = input_units

    @property
    def absolute_deadline(self):
        return self.arrival_time + self.deadline

    def scheduler_request(self):
        return JobRequest(
            self.job_id, self.cpu_required, self.memory_required,
            self.arrival_time, self.absolute_deadline, self.job_type, self.input_units,
        )

    def __str__(self):
        return (
            f"Job {self.job_id} | "
            f"CPU: {self.cpu_required} | "
            f"Memory: {self.memory_required} GB | "
            f"Arrival: {self.arrival_time}s | "
            f"Deadline: {self.absolute_deadline}s | "
            f"Type: {self.job_type}"
        )
