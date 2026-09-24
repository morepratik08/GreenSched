class EnergyModel:
    """
    Energy consumption model for GreenSched.

    Duration is provided in seconds.
    Energy is returned in kWh.
    """

    # Server power model
    IDLE_POWER_KW = 0.10
    MAX_POWER_KW = 0.50

    def calculate_server_energy(self, server, duration):
        """
        Calculate energy consumed by one server.

        Parameters:
            server: Server object
            duration: Duration in seconds

        Returns:
            float: Energy consumption in kWh
        """

        if duration < 0:
            raise ValueError("duration cannot be negative")

        # Use average of CPU and memory utilization.
        cpu_utilization = server.get_cpu_utilization() / 100.0
        memory_utilization = server.get_memory_utilization() / 100.0

        utilization = (
            cpu_utilization + memory_utilization
        ) / 2.0

        # Linear power model between idle and maximum power.
        power_kw = (
            self.IDLE_POWER_KW
            + utilization
            * (self.MAX_POWER_KW - self.IDLE_POWER_KW)
        )

        # Convert seconds to hours.
        duration_hours = duration / 3600.0

        energy_kwh = power_kw * duration_hours

        return energy_kwh

    def calculate_total_energy(self, servers, duration):
        """
        Calculate total energy consumed by all servers.

        Parameters:
            servers: List of Server objects
            duration: Duration in seconds

        Returns:
            float: Total energy consumption in kWh
        """

        if duration < 0:
            raise ValueError("duration cannot be negative")

        total_energy = 0.0

        for server in servers:
            total_energy += self.calculate_server_energy(
                server,
                duration
            )

        return total_energy