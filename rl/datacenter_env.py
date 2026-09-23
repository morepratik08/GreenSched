"""
GreenSchedEnv - Gymnasium environment wrapping the GreenSched DataCenter simulator.

Owned by: Person B (RL & Evaluation track)
Per COLLABORATION_PLAN.md, Sections 17-20.

This environment does NOT reimplement scheduling logic, the DataCenter, Server,
Job, or Energy/Renewable models. It only wraps Person A's simulator components
and exposes them through the Gymnasium API for PPO.
"""

import numpy as np
import gymnasium as gym
from gymnasium import spaces

from environment.server import Server
from environment.datacenter import DataCenter
from simulation.job_generator import generate_jobs
from simulation.renewable_model import RenewableEnergyModel
from simulation.energy_model import EnergyModel


# ---------------------------------------------------------------------------
# Reward configuration - named constants per Section 20 of the collaboration
# plan. These are an experimental design choice; tune them during training,
# and document any change here rather than scattering magic numbers below.
# ---------------------------------------------------------------------------
ENERGY_PENALTY_WEIGHT = 1.0
RENEWABLE_REWARD_WEIGHT = 1.0
DEADLINE_PENALTY_WEIGHT = 5.0
INVALID_ACTION_PENALTY = -2.0
COMPLETION_REWARD = 1.0


class GreenSchedEnv(gym.Env):
    """
    Gymnasium environment for the GreenSched job-scheduling problem.

    Observation (fixed shape, per Section 18):
        [per-server CPU utilization]      (num_servers,)  -- normalized 0-1
        [per-server memory utilization]   (num_servers,)  -- normalized 0-1
        [renewable energy availability]   (1,)
        [current job cpu_required]        (1,)
        [current job memory_required]     (1,)
        [current job execution_time]      (1,)
        [current job deadline]            (1,)
        [current simulation time]         (1,)

    Action (per Section 19):
        Discrete(num_servers) -> server_id to place the current job on

    Reward (per Section 20):
        Weighted combination of energy cost, renewable-energy utilization,
        deadline compliance, and validity of the chosen action.
    """

    metadata = {"render_modes": []}

    def __init__(
        self,
        num_servers=5,
        cpu_capacity=100,
        memory_capacity=16,
        jobs_per_episode=50,
        seed=None,
    ):
        super().__init__()

        self.num_servers = num_servers
        self.cpu_capacity = cpu_capacity
        self.memory_capacity = memory_capacity
        self.jobs_per_episode = jobs_per_episode
        self._episode_seed = seed

        # --- Gymnasium spaces --------------------------------------------
        # cpu_util(N) + mem_util(N) + renewable(1) + job_cpu(1) + job_mem(1)
        # + job_exec(1) + job_deadline(1) + sim_time(1)
        obs_dim = (2 * self.num_servers) + 6
        self.observation_space = spaces.Box(
            low=0.0, high=np.inf, shape=(obs_dim,), dtype=np.float32
        )
        self.action_space = spaces.Discrete(self.num_servers)

        # --- Simulation components (rebuilt fresh on every reset) --------
        self.data_center = None
        self.renewable_model = RenewableEnergyModel()
        self.energy_model = EnergyModel()
        self.jobs = []
        self.current_job_index = 0
        self.current_time = 0

    # ----------------------------------------------------------------------
    def reset(self, seed=None, options=None):
        super().reset(seed=seed)
        use_seed = seed if seed is not None else self._episode_seed

        servers = [
            Server(
                server_id=i,
                cpu_capacity=self.cpu_capacity,
                memory_capacity=self.memory_capacity,
            )
            for i in range(self.num_servers)
        ]
        self.data_center = DataCenter(servers)

        self.jobs = generate_jobs(self.jobs_per_episode, seed=use_seed, start_job_id=0)
        self.current_job_index = 0
        self.current_time = 0

        observation = self._build_observation()
        info = {}
        return observation, info

    # ----------------------------------------------------------------------
    def step(self, action):
        job = self.jobs[self.current_job_index]
        server_id = int(action)

        server = self.data_center.get_server(server_id)
        valid_action = server.can_accept_job(job.cpu_required, job.memory_required)

        reward = 0.0
        info = {"valid_action": valid_action}

        if valid_action:
            success = self.data_center.assign_job(job, server_id)
            if success:
                reward += COMPLETION_REWARD

                # job.execution_time and calculate_server_energy's duration
                # both use seconds (per Interface Clarifications #5), so this
                # is passed directly without unit conversion.
                energy_used = self.energy_model.calculate_server_energy(
                    server, job.execution_time
                )
                renewable_availability = self.renewable_model.get_renewable_availability(
                    self.current_time
                )

                reward -= ENERGY_PENALTY_WEIGHT * energy_used
                reward += RENEWABLE_REWARD_WEIGHT * renewable_availability * energy_used

                projected_completion = self.current_time + job.execution_time
                if projected_completion > job.deadline:
                    reward -= DEADLINE_PENALTY_WEIGHT
                    info["deadline_violation"] = True
            else:
                # can_accept_job said yes but assign_job failed -> per
                # Section 34, treat as an unsuccessful action, not a crash.
                reward += INVALID_ACTION_PENALTY
        else:
            reward += INVALID_ACTION_PENALTY

        # advance_time() is meant to be called repeatedly as the simulation
        # progresses (Interface Clarifications #8), not once for the whole
        # batch. Calling it once per step (per job scheduled) satisfies that.
        self.current_time += job.execution_time
        self.data_center.advance_time(job.execution_time)

        self.current_job_index += 1
        terminated = self.current_job_index >= len(self.jobs)
        truncated = False

        observation = self._build_observation()
        return observation, reward, terminated, truncated, info

    # ----------------------------------------------------------------------
    def _build_observation(self):
        servers = self.data_center.get_servers()
        # Server.get_cpu_utilization()/get_memory_utilization() return a
        # 0-100 percentage (per GreenSched_Interface_Clarifications.md, #4),
        # not a 0-1 fraction. Normalize here so the observation stays in a
        # consistent 0-1-ish range for PPO.
        cpu_utils = [s.get_cpu_utilization() / 100.0 for s in servers]
        mem_utils = [s.get_memory_utilization() / 100.0 for s in servers]

        if self.current_job_index < len(self.jobs):
            job = self.jobs[self.current_job_index]
            job_cpu = job.cpu_required
            job_mem = job.memory_required
            job_exec = job.execution_time
            job_deadline = job.deadline
        else:
            # No more jobs this episode - pad with zeros.
            job_cpu = job_mem = job_exec = job_deadline = 0.0

        renewable = self.renewable_model.get_renewable_availability(self.current_time)

        obs = np.array(
            cpu_utils
            + mem_utils
            + [renewable, job_cpu, job_mem, job_exec, job_deadline, self.current_time],
            dtype=np.float32,
        )
        return obs
