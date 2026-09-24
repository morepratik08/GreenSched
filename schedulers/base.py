class BaseScheduler:
    """
    Base class for all GreenSched scheduling algorithms.
    """

    def schedule(self, job, data_center):
        """
        Select a feasible server for the given job.

        Returns:
            int: Selected server ID
            None: If no feasible server exists
        """

        raise NotImplementedError(
            "Subclasses must implement schedule()"
        )