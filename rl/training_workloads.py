"""Seeded training episodes using synthetic workloads and Borg training blocks."""

import random
from math import ceil

from evaluation.synthetic_heuristics import HORIZON, SCENARIOS, workload
from simulation.renewable_model import RenewableEnergyModel


TRACE_JOBS_PER_EPISODE = 50


class TrainingWorkloads:
    def __init__(self, trace):
        if trace.split != "train":
            raise ValueError("PPO training requires the Borg training split")
        if len(trace.tasks) < TRACE_JOBS_PER_EPISODE:
            raise ValueError(f"PPO training needs at least {TRACE_JOBS_PER_EPISODE} Borg tasks")
        self.trace = trace

    def __call__(self, seed):
        rng = random.Random(seed)
        if rng.randrange(2) == 0:
            scenario = rng.choice(SCENARIOS)
            # Keep the workload seeds distinct from the synthetic study splits.
            jobs = workload(scenario, seed=rng.randrange(100_000, 2**32))
            return {
                "jobs": jobs,
                "horizon": HORIZON,
                "renewable_model": RenewableEnergyModel(scenario.renewable_fraction),
                "workload_source": "synthetic",
            }

        jobs = self.trace.sample_training_jobs(TRACE_JOBS_PER_EPISODE, seed=rng.getrandbits(64))
        horizon = ceil(jobs[-1].arrival_time) + self.trace.max_service_budget + len(jobs)
        return {
            "jobs": jobs,
            "horizon": horizon,
            "renewable_model": RenewableEnergyModel(rng.choice((0.5, None))),
            "workload_source": "borg_train",
        }
