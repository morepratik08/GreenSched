from schedulers.base import BaseScheduler


class GreedyLeastLoadedScheduler(BaseScheduler):
    """
    Greedy scheduler that selects the feasible server
    with the lowest average CPU and memory utilization.
    """

    def schedule(self, job, data_center):

        feasible_servers = []

        for server in data_center.get_servers():

            if server.can_accept_job(
                job.cpu_required,
                job.memory_required
            ):
                feasible_servers.append(server)

        if not feasible_servers:
            return None

        selected_server = min(
            feasible_servers,
            key=lambda server: (
                server.get_cpu_utilization()
                + server.get_memory_utilization()
            ) / 2
        )

        return selected_server.server_id