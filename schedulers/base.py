from dataclasses import dataclass


@dataclass(frozen=True)
class SchedulingDecision:
    job_id: int
    server_id: int | None


class BaseScheduler:
    """
    Base class for all GreenSched scheduling algorithms.
    """

    def decide(self, requests, state):
        """Use FIFO by default. A decision with no server requests deferral."""
        candidates = requests if state.parallel_dispatch else requests[:1]
        for request in candidates:
            server_id = self.schedule(request, state)
            if server_id is not None:
                return SchedulingDecision(request.job_id, server_id)
        return None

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
