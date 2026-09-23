class Simulation:

    def __init__(
        self,
        data_center,
        scheduler,
        jobs,
        renewable_model,
        energy_model
    ):
        self.data_center = data_center
        self.scheduler = scheduler
        self.jobs = jobs
        self.renewable_model = renewable_model
        self.energy_model = energy_model

    def run(self):
        """
        Run the complete scheduling simulation.

        All jobs are initially available to the scheduler.
        Time advances in one-second intervals until all
        accepted jobs are completed.
        """

        total_jobs = len(self.jobs)

        # Schedule jobs
        unscheduled_jobs = []

        for job in self.jobs:

            server_id = self.scheduler.schedule(
                job,
                self.data_center
            )

            if server_id is None:
                unscheduled_jobs.append(job)
                continue

            assigned = self.data_center.assign_job(
                job,
                server_id
            )

            if not assigned:
                unscheduled_jobs.append(job)

        # Track energy during simulation
        total_energy_kwh = 0.0
        renewable_energy_kwh = 0.0
        grid_energy_kwh = 0.0

        # Simulation continues until all accepted jobs finish
        while self.data_center.running_jobs:

            # Energy consumed during this one-second interval
            duration = 1

            interval_energy = self.energy_model.calculate_total_energy(
                self.data_center.get_servers(),
                duration
            )

            total_energy_kwh += interval_energy

            # Renewable availability at current simulation time
            renewable_availability = (
                self.renewable_model.get_renewable_availability(
                    self.data_center.current_time
                )
            )

            renewable_energy = (
                interval_energy * renewable_availability
            )

            grid_energy = (
                interval_energy - renewable_energy
            )

            renewable_energy_kwh += renewable_energy
            grid_energy_kwh += grid_energy

            # Advance simulation
            self.data_center.advance_time(duration)

        # Calculate completed jobs
        completed_jobs = len(
            self.data_center.completed_jobs
        )

        # Calculate deadline violations
        deadline_violations = sum(
            1
            for record in self.data_center.get_completion_records()
            if record["deadline_violated"]
        )

        # Calculate server utilization
        server_utilizations = {}

        for server in self.data_center.get_servers():

            server_utilizations[server.server_id] = {
                "cpu_utilization": (
                    server.get_cpu_utilization()
                ),
                "memory_utilization": (
                    server.get_memory_utilization()
                )
            }

        # Average server utilization
        if server_utilizations:

            average_cpu_utilization = (
                sum(
                    data["cpu_utilization"]
                    for data in server_utilizations.values()
                )
                / len(server_utilizations)
            )

            average_memory_utilization = (
                sum(
                    data["memory_utilization"]
                    for data in server_utilizations.values()
                )
                / len(server_utilizations)
            )

        else:
            average_cpu_utilization = 0.0
            average_memory_utilization = 0.0

        # Renewable utilization
        if total_energy_kwh > 0:
            renewable_utilization = (
                renewable_energy_kwh / total_energy_kwh
            )
        else:
            renewable_utilization = 0.0

        # Simulation results
        results = {
            "completed_jobs": completed_jobs,
            "total_jobs": total_jobs,
            "deadline_violations": deadline_violations,

            "total_energy_kwh": total_energy_kwh,
            "renewable_energy_kwh": renewable_energy_kwh,
            "grid_energy_kwh": grid_energy_kwh,

            "simulation_time": (
                self.data_center.current_time
            ),

            "server_utilizations": server_utilizations,

            "average_cpu_utilization": (
                average_cpu_utilization
            ),

            "average_memory_utilization": (
                average_memory_utilization
            ),

            "renewable_utilization": (
                renewable_utilization
            ),

            "rejected_jobs": len(
                self.data_center.rejected_jobs
            )
        }

        return results