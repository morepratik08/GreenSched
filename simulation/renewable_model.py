import math


class RenewableEnergyModel:
    """
    Deterministic model of renewable energy availability.

    Renewable availability is represented as a value between 0.0 and 1.0:

        0.0 -> no renewable energy available
        1.0 -> maximum renewable energy availability
    """

    def __init__(self, constant_availability=None):
        if constant_availability is not None and not 0 <= constant_availability <= 1:
            raise ValueError("constant_availability must be between 0 and 1")
        self.constant_availability = constant_availability
        # One complete renewable cycle in seconds.
        self.period = 60.0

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

        # Smooth deterministic cycle.
        availability = (
            0.5
            + 0.5 * math.sin(
                (2 * math.pi * time / self.period)
                - (math.pi / 2)
            )
        )

        # Protect against floating-point values slightly outside [0, 1].
        return max(0.0, min(1.0, availability))
