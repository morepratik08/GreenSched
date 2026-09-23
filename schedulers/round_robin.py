from schedulers.base import BaseScheduler


class RoundRobinScheduler(BaseScheduler):
    """
    Round Robin scheduler.

    Servers are considered in cyclic order.
    Only feasible servers are selected.
    """

    def __init__(self):
        self.current_index = 0

    def schedule(self, job, data_center):
        servers = data_center.get_servers()

        if not servers:
            return None

        num_servers = len(servers)

        for offset in range(num_servers):

            index = (
                self.current_index + offset
            ) % num_servers

            server = servers[index]

            if server.can_accept_job(
                job.cpu_required,
                job.memory_required
            ):
                self.current_index = (
                    index + 1
                ) % num_servers

                return server.server_id

        return None