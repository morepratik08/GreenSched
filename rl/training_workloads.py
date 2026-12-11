"""Seeded training episodes using synthetic workloads and Borg training blocks."""

import random
from math import ceil

from evaluation.synthetic_heuristics import HORIZON, SCENARIOS, workload
from simulation.renewable_model import RenewableEnergyModel


TRACE_JOBS_PER_EPISODE = 50
LONG_TRACE_JOBS_PER_EPISODE = 120


class TrainingWorkloads:
    def __init__(self, trace, *, extended_borg=False):
        if trace.split != "train":
            raise ValueError("Policy training requires the Borg training split")
        required_jobs = LONG_TRACE_JOBS_PER_EPISODE if extended_borg else TRACE_JOBS_PER_EPISODE
        if len(trace.tasks) < required_jobs:
            raise ValueError(f"Policy training needs at least {required_jobs} Borg tasks")
        self.trace = trace
        self.extended_borg = extended_borg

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

        block_seed = rng.getrandbits(64)
        renewable_fraction = rng.choice((0.5, None))
        # A quarter of Borg episodes use longer blocks and the full replay horizon.
        use_long_block = self.extended_borg and rng.randrange(4) == 0
        num_jobs = LONG_TRACE_JOBS_PER_EPISODE if use_long_block else TRACE_JOBS_PER_EPISODE
        jobs = self.trace.sample_training_jobs(num_jobs, seed=block_seed)
        horizon = self.trace.evaluation_horizon() if use_long_block else (
            ceil(jobs[-1].arrival_time) + self.trace.max_service_budget + len(jobs)
        )
        return {
            "jobs": jobs,
            "horizon": horizon,
            "renewable_model": RenewableEnergyModel(renewable_fraction),
            "workload_source": "borg_train_extended" if use_long_block else "borg_train",
        }
