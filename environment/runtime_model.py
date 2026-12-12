from dataclasses import dataclass
from math import isfinite


# Synthetic workload assumptions, in billion operations per input unit and bytes per operation.
OPERATIONS_PER_INPUT_UNIT = 4.0
MEMORY_TRAFFIC = {
    "CPU": (0.5, 0.1),
    "Balanced": (2.0, 1.5),
    "Memory": (4.0, 4.0),
}


@dataclass(frozen=True)
class HardwareProfile:
    cores: int = 4
    clock_ghz: float = 3.0
    operations_per_cycle: float = 2.0
    cache_bandwidth_gb_s: float = 120.0
    memory_bandwidth_gb_s: float = 24.0

    def __post_init__(self):
        if not isinstance(self.cores, int) or isinstance(self.cores, bool) or self.cores <= 0:
            raise ValueError("cores must be a positive integer")
        for value in (self.clock_ghz, self.operations_per_cycle, self.cache_bandwidth_gb_s,
                      self.memory_bandwidth_gb_s):
            if not isfinite(value) or value <= 0:
                raise ValueError("Hardware rates must be finite and positive")

    def compute_rate(self, job, server):
        return (self.cores * job.cpu_required / server.cpu_capacity
                * self.clock_ghz * self.operations_per_cycle)

    def processing_rate(self, job, server, *, competing_memory_gb):
        """Model throughput in billion operations per second."""
        cache_bytes, memory_bytes = MEMORY_TRAFFIC.get(job.job_type, MEMORY_TRAFFIC["Balanced"])
        # Model bandwidth contention using peers' memory reservations as a proxy.
        memory_share = 1 / (1 + competing_memory_gb / server.memory_capacity)
        return min(
            self.compute_rate(job, server),
            self.cache_bandwidth_gb_s / cache_bytes,
            self.memory_bandwidth_gb_s * memory_share / memory_bytes,
        )


@dataclass
class RuntimeEstimate:
    total_inputs: float
    initial_seconds: float | None
    rate: float
    processed_inputs: float = 0.0
    modeled_seconds: float | None = None
    first_revised_seconds: float | None = None

    @property
    def remaining_seconds(self):
        return max(0.0, self.total_inputs - self.processed_inputs) / self.rate if self.rate > 0 else None


class RuntimeModel:
    """Predict run times using simulated hardware and observed input progress."""

    def __init__(self, hardware, *, alpha=0.3):
        if not 0 < alpha <= 1:
            raise ValueError("alpha must be in (0, 1]")
        self.hardware = hardware
        self.alpha = alpha
        self._observed_rate_factors = {}

    def processing_rate(self, job, server):
        peers = [peer for peer in server.running_jobs if peer.job_id != job.job_id]
        competing_memory = sum(peer.memory_required for peer in peers)
        reservation_rate = self.hardware.processing_rate(job, server, competing_memory_gb=competing_memory)
        modeled_jobs = [job, *(peer for peer in peers if peer.input_units is not None)]
        cache_demand = memory_demand = 0.0
        for candidate in modeled_jobs:
            cache_bytes, memory_bytes = MEMORY_TRAFFIC.get(candidate.job_type, MEMORY_TRAFFIC["Balanced"])
            compute = self.hardware.compute_rate(candidate, server)
            cache_demand += cache_bytes * compute
            memory_demand += memory_bytes * compute
        compute = self.hardware.compute_rate(job, server)
        share = min(1.0, self.hardware.cache_bandwidth_gb_s / cache_demand if cache_demand else 1.0,
                    self.hardware.memory_bandwidth_gb_s / memory_demand if memory_demand else 1.0)
        return min(reservation_rate, compute * share)

    def estimate(self, job, server):
        if job.input_units is None:
            return None
        modeled_rate = self.processing_rate(job, server) / OPERATIONS_PER_INPUT_UNIT
        key = (server.server_id, job.job_type)
        rate = modeled_rate * self._observed_rate_factors.get(key, 1.0)
        seconds = job.input_units / rate if rate > 0 else None
        return RuntimeEstimate(job.input_units, seconds, rate,
                               modeled_seconds=job.input_units / modeled_rate if modeled_rate > 0 else None)

    def estimate_runtime(self, job, server):
        estimate = self.estimate(job, server)
        return estimate.initial_seconds if estimate is not None else None

    def observe_progress(self, job, server, estimate, *, processed_inputs, elapsed_seconds, modeled_rate):
        observed_rate = processed_inputs / elapsed_seconds
        # Apply alpha per simulated second, including intervals split by another job's completion.
        weight = 1 - (1 - self.alpha) ** elapsed_seconds
        estimate.rate += weight * (observed_rate - estimate.rate)
        estimate.processed_inputs += processed_inputs

        reference_rate = modeled_rate / OPERATIONS_PER_INPUT_UNIT
        if reference_rate > 0:
            key = (server.server_id, job.job_type)
            previous = self._observed_rate_factors.get(key, 1.0)
            self._observed_rate_factors[key] = previous + weight * (observed_rate / reference_rate - previous)
