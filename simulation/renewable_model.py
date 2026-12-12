import math


class RenewableEnergyModel:
    """
    Deterministic model of renewable energy availability.

    Renewable availability is represented as a value between 0.0 and 1.0:

        0.0 -> no renewable energy available
        1.0 -> maximum renewable energy availability
    """

    def __init__(self, constant_availability=None, *, phase=0, profile=None, capacity_kw=None):
        if constant_availability is not None and not 0 <= constant_availability <= 1:
            raise ValueError("constant_availability must be between 0 and 1")
        self.constant_availability = constant_availability
        if not math.isfinite(phase):
            raise ValueError("Renewable phase must be finite")
        self.phase = phase
        if capacity_kw is not None and (not math.isfinite(capacity_kw) or capacity_kw < 0):
            raise ValueError("Renewable capacity must be finite and non-negative")
        self.capacity_kw = capacity_kw
        self.profile = tuple(profile) if profile is not None else None
        if self.profile is not None and (
            not self.profile or any(not 0 <= fraction <= 1 for fraction in self.profile)
        ):
            raise ValueError("Renewable profile requires finite fractions between 0 and 1")
        if self.profile is not None and constant_availability is not None:
            raise ValueError("Choose either a constant availability or a time series")
        # One complete renewable cycle in seconds.
        self.period = 60.0

    def supplied_energy(self, demand_kwh, duration, availability):
        if self.capacity_kw is None:
            return demand_kwh * availability
        return min(demand_kwh, self.capacity_kw * availability * duration / 3600)

    def get_renewable_availability(self, time):
        """
        Return renewable energy availability at the given simulation time.

        Parameters:
            time (float): Simulation time in seconds.

        Returns:
            float: Renewable availability in the range [0.0, 1.0].
        """

        if time < 0:
            raise ValueError("time cannot be negative")
        if self.constant_availability is not None:
            return self.constant_availability
        if self.profile is not None:
            return self.profile[min(int(time), len(self.profile) - 1)]

        # Smooth deterministic cycle.
        availability = (
            0.5
            + 0.5 * math.sin(
                (2 * math.pi * (time + self.phase) / self.period)
                - (math.pi / 2)
            )
        )

        # Protect against floating-point values slightly outside [0, 1].
        return max(0.0, min(1.0, availability))
