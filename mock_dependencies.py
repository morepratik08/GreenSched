"""
TEMPORARY mock implementations of Person A's components, matching the
documented interfaces in COLLABORATION_PLAN.md exactly.

Purpose: let Person B test GreenSchedEnv end-to-end before Person A's real
environment/datacenter.py, simulation/renewable_model.py, and
simulation/energy_model.py land.

DELETE THIS FILE once the real implementations are pulled from the repo.
Do not commit this file to the shared repo, and do not import from it inside
rl/datacenter_env.py — only use it standalone for local testing, e.g.:

    python mock_dependencies.py

or swap the real imports for these temporarily in a scratch script.
"""

import random


# ---------------------------------------------------------------------------
# Mirrors environment/server.py (Section 7) - already implemented by Person A
# and confirmed working via his test_server.py, so this mock isn't strictly
# needed, but included here so this file is fully self-contained/runnable.
# ---------------------------------------------------------------------------
class Server:
    def __init__(self, server_id, cpu_capacity=100, memory_capacity=16):
        self.server_id = server_id
        self.cpu_capacity = cpu_capacity
        self.memory_capacity = memory_capacity
        self.cpu_used = 0
        self.memory_used = 0
        self.running_jobs = []

    def get_cpu_utilization(self):
        return (self.cpu_used / self.cpu_capacity) * 100

    def get_memory_utilization(self):
        return (self.memory_used / self.memory_capacity) * 100

    def can_accept_job(self, cpu_required, memory_required):
        return (
            self.cpu_used + cpu_required <= self.cpu_capacity
            and self.memory_used + memory_required <= self.memory_capacity
        )

    def assign_job(self, job):
        if not self.can_accept_job(job.cpu_required, job.memory_required):
            return False
        self.cpu_used += job.cpu_required
        self.memory_used += job.memory_required
        self.running_jobs.append(job)
        return True

    def release_job(self, job):
        if job in self.running_jobs:
            self.cpu_used -= job.cpu_required
            self.memory_used -= job.memory_required
            self.running_jobs.remove(job)


# ---------------------------------------------------------------------------
# Mirrors environment/job.py (Section 8) - already implemented, mocked here
# only so generate_jobs() below has something to construct.
# ---------------------------------------------------------------------------
class Job:
    def __init__(self, job_id, cpu_required, memory_required, execution_time, deadline, job_type):
        self.job_id = job_id
        self.cpu_required = cpu_required
        self.memory_required = memory_required
        self.execution_time = execution_time
        self.deadline = deadline
        self.job_type = job_type


# ---------------------------------------------------------------------------
# Mirrors environment/datacenter.py (Section 9) - THIS is the one you're
# actually blocked on right now.
# ---------------------------------------------------------------------------
class DataCenter:
    def __init__(self, servers):
        self._servers = {s.server_id: s for s in servers}
        self.current_time = 0

    def get_server(self, server_id):
        return self._servers[server_id]

    def get_servers(self):
        return list(self._servers.values())

    def assign_job(self, job, server_id):
        server = self._servers[server_id]
        return server.assign_job(job)

    def advance_time(self, seconds):
        self.current_time += seconds
        # Minimal mock: release jobs whose execution_time has elapsed since
        # assignment. A real implementation would track per-job start time;
        # this mock just releases everything after each call for simplicity,
        # which is fine for exercising GreenSchedEnv's shapes/flow only -
        # NOT representative of real scheduling behavior.
        for server in self._servers.values():
            for job in list(server.running_jobs):
                server.release_job(job)

    def get_state(self):
        return {
            "current_time": self.current_time,
            "servers": [
                {
                    "server_id": s.server_id,
                    "cpu_utilization": s.get_cpu_utilization(),
                    "memory_utilization": s.get_memory_utilization(),
                }
                for s in self._servers.values()
            ],
        }


# ---------------------------------------------------------------------------
# Mirrors simulation/renewable_model.py (Section 11)
# ---------------------------------------------------------------------------
class RenewableEnergyModel:
    def get_renewable_availability(self, time):
        # Simple deterministic day/night-style cycle in [0.0, 1.0], just so
        # the value actually changes over simulated time during testing.
        cycle_position = (time % 600) / 600  # arbitrary 600s "day" for testing
        return max(0.0, 0.5 + 0.5 * (0.5 - abs(cycle_position - 0.5)) * 2)


# ---------------------------------------------------------------------------
# Mirrors simulation/energy_model.py (Section 12)
# ---------------------------------------------------------------------------
class EnergyModel:
    def calculate_server_energy(self, server, duration):
        # duration in seconds (per Interface Clarifications #5), converted
        # to hours internally for a kWh result.
        assumed_power_kw = 0.2  # arbitrary placeholder wattage for testing
        hours = duration / 3600.0
        return assumed_power_kw * hours

    def calculate_total_energy(self, servers, duration):
        return sum(self.calculate_server_energy(s, duration) for s in servers)


# ---------------------------------------------------------------------------
# Mirrors simulation/job_generator.py (Section 10)
# ---------------------------------------------------------------------------
def generate_jobs(num_jobs, seed=None, start_job_id=0):
    rng = random.Random(seed)
    jobs = []
    job_types = ["compute", "io", "batch"]
    for i in range(num_jobs):
        jobs.append(
            Job(
                job_id=start_job_id + i,
                cpu_required=rng.randint(5, 40),
                memory_required=rng.randint(1, 8),
                execution_time=rng.randint(10, 120),  # seconds
                deadline=rng.randint(60, 600),  # seconds
                job_type=rng.choice(job_types),
            )
        )
    return jobs


if __name__ == "__main__":
    # Quick standalone sanity check of the mocks themselves.
    servers = [Server(i) for i in range(3)]
    dc = DataCenter(servers)
    jobs = generate_jobs(5, seed=42)
    print(f"Generated {len(jobs)} jobs")
    print(dc.get_state())
