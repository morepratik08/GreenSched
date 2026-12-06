"""Replay a prepared Borg task window or sample a contiguous training block."""

import json
import random
from dataclasses import dataclass
from math import ceil
from pathlib import Path

from environment.job import Job


MICROSECONDS_PER_SECOND = 1_000_000


@dataclass(frozen=True)
class TraceTask:
    collection_id: int
    task_index: int
    submit_us: int
    start_us: int
    finish_us: int
    cpu_fraction: float
    memory_fraction: float


@dataclass(frozen=True)
class TraceWorkload:
    split: str
    window_start_us: int
    arrival_end_us: int
    observation_end_us: int
    tasks: tuple[TraceTask, ...]
    trace_seconds_per_simulated_second: int = 5
    min_service_budget: int = 60
    max_service_budget: int = 180

    @classmethod
    def load(cls, path):
        fields = json.loads(Path(path).read_text(encoding="utf-8"))
        fields["tasks"] = tuple(TraceTask(**task) for task in fields["tasks"])
        return cls(**fields)

    def replay_jobs(self, *, seed=42, cpu_capacity=100, memory_capacity=16):
        """Preserve arrival times within the original window for a matched replay."""
        return self._build_jobs(
            self.tasks, self.window_start_us, random.Random(seed), cpu_capacity, memory_capacity,
        )

    def sample_training_jobs(self, num_jobs, *, seed, cpu_capacity=100, memory_capacity=16):
        """Keep the observed gaps and resource correlations in a seeded, contiguous block."""
        if self.split != "train":
            raise ValueError("Only the training window can supply training workloads")
        if not 1 <= num_jobs <= len(self.tasks):
            raise ValueError("num_jobs must be within the size of the training window")

        rng = random.Random(seed)
        first_index = rng.randrange(len(self.tasks) - num_jobs + 1)
        block = self.tasks[first_index:first_index + num_jobs]
        return self._build_jobs(block, block[0].submit_us, rng, cpu_capacity, memory_capacity)

    def evaluation_horizon(self):
        observation_seconds = self._simulated_seconds(self.observation_end_us - self.window_start_us)
        return ceil(observation_seconds) + self.max_service_budget

    def _simulated_seconds(self, microseconds):
        return microseconds / (MICROSECONDS_PER_SECOND * self.trace_seconds_per_simulated_second)

    def _build_jobs(self, tasks, origin_us, rng, cpu_capacity, memory_capacity):
        return [
            Job(
                job_id=index,
                cpu_required=task.cpu_fraction * cpu_capacity,
                memory_required=task.memory_fraction * memory_capacity,
                deadline=rng.randint(self.min_service_budget, self.max_service_budget),
                job_type="Borg batch-like task",
                arrival_time=self._simulated_seconds(task.submit_us - origin_us),
                # Recorded schedule-to-finish time calibrates internal work at rate 1.
                work_required=self._simulated_seconds(task.finish_us - task.start_us),
            )
            for index, task in enumerate(tasks)
        ]
