"""
GreenSchedEnv - Gymnasium environment wrapping the GreenSched DataCenter
simulator.

Owned by: Person B (RL & Evaluation track)

This environment does NOT reimplement scheduling logic, the DataCenter,
Server, Job, or Energy/Renewable models. It only wraps the simulator
components and exposes them through the Gymnasium API for PPO.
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
# Simulation configuration
# ---------------------------------------------------------------------------

# One second per RL step.
#
# This allows multiple jobs assigned to different servers to execute
# concurrently.
SIMULATION_TIME_STEP = 1.0


# ---------------------------------------------------------------------------
# Reward configuration
# ---------------------------------------------------------------------------

# Reward for successfully assigning the current job.
ASSIGNMENT_REWARD = 0.5

# EnergyModel returns energy in kWh. These values are numerically small,
# so scale them only inside the RL reward.
#
# The actual reported energy_kwh values remain unchanged.
ENERGY_REWARD_SCALE = 1000.0

# Penalize grid/non-renewable energy.
ENERGY_PENALTY_WEIGHT = 1.0

# Reward energy consumption when renewable availability is high.
RENEWABLE_REWARD_WEIGHT = 1.0

# Penalize deadline violations.
DEADLINE_PENALTY_WEIGHT = 5.0

# Penalize invalid scheduling decisions.
INVALID_ACTION_PENALTY = -1.0


class GreenSchedEnv(gym.Env):
    """
    Gymnasium environment for the GreenSched job-scheduling problem.

    Observation:
        [per-server CPU utilization]      (num_servers,)
        [per-server memory utilization]   (num_servers,)
        [renewable energy availability]   (1,)
        [current job cpu_required]        (1,)
        [current job memory_required]     (1,)
        [current job execution_time]      (1,)
        [current job deadline]            (1,)
        [current simulation time]         (1,)

    Action:
        Discrete(num_servers) -> server ID to place current job on

    Reward:
        Weighted combination of:
        - successful assignment
        - grid/non-renewable energy
        - renewable-energy availability
        - deadline violations
        - invalid scheduling actions

    The simulation advances by SIMULATION_TIME_STEP after each scheduling
    decision. Jobs assigned to different servers execute concurrently.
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

        # ------------------------------------------------------------------
        # Gymnasium spaces
        # ------------------------------------------------------------------

        # CPU utilization: N
        # Memory utilization: N
        # Renewable availability: 1
        # Job CPU: 1
        # Job memory: 1
        # Job execution time: 1
        # Job deadline: 1
        # Simulation time: 1
        #
        # Total = 2*N + 6
        obs_dim = (2 * self.num_servers) + 6

        self.observation_space = spaces.Box(
            low=0.0,
            high=np.inf,
            shape=(obs_dim,),
            dtype=np.float32,
        )

        # Action = server ID.
        self.action_space = spaces.Discrete(self.num_servers)

        # ------------------------------------------------------------------
        # Simulation components
        # ------------------------------------------------------------------

        self.data_center = None
        self.renewable_model = RenewableEnergyModel()
        self.energy_model = EnergyModel()

        self.jobs = []
        self.current_job_index = 0
        self.current_time = 0.0

    # ----------------------------------------------------------------------
    # Reset
    # ----------------------------------------------------------------------

    def reset(self, seed=None, options=None):
        """
        Reset the environment and create a fresh DataCenter and workload.
        """

        super().reset(seed=seed)

        use_seed = (
            seed
            if seed is not None
            else self._episode_seed
        )

        # Create fresh servers for every episode.
        servers = [
            Server(
                server_id=i,
                cpu_capacity=self.cpu_capacity,
                memory_capacity=self.memory_capacity,
            )
            for i in range(self.num_servers)
        ]

        # Create fresh DataCenter.
        self.data_center = DataCenter(servers)

        # Generate reproducible workload.
        self.jobs = generate_jobs(
            self.jobs_per_episode,
            seed=use_seed,
            start_job_id=0,
        )

        self.current_job_index = 0
        self.current_time = 0.0

        observation = self._build_observation()
        info = {}

        return observation, info

    # ----------------------------------------------------------------------
    # Step
    # ----------------------------------------------------------------------

    def step(self, action):
        """
        Execute one scheduling decision.

        One RL step:

            1. Select server for current job.
            2. Attempt assignment.
            3. Calculate energy for the current interval.
            4. Advance simulation by one second.
            5. Allow all running jobs to progress concurrently.
            6. Detect completed jobs.
            7. Evaluate deadline violations.
            8. Move to next job if assignment succeeded.
            9. Drain remaining jobs after all jobs are assigned.
        """

        # ------------------------------------------------------------------
        # Current job
        # ------------------------------------------------------------------

        job = self.jobs[self.current_job_index]
        server_id = int(action)

        server = self.data_center.get_server(server_id)

        # Check whether selected server can accept job.
        valid_action = server.can_accept_job(
            job.cpu_required,
            job.memory_required,
        )

        reward = 0.0

        info = {
            "valid_action": valid_action,
            "simulation_time_step": SIMULATION_TIME_STEP,
        }

        # Track completion records before this step.
        previous_completion_count = len(
            self.data_center.get_completion_records()
        )

        # ------------------------------------------------------------------
        # Job assignment
        # ------------------------------------------------------------------

        if valid_action:

            success = self.data_center.assign_job(
                job,
                server_id,
            )

            if success:
                reward += ASSIGNMENT_REWARD

                info["assignment_success"] = True
                info["assigned_server"] = server_id

            else:
                # Feasibility check passed but authoritative assignment
                # failed.
                reward += INVALID_ACTION_PENALTY

                info["assignment_success"] = False

        else:

            reward += INVALID_ACTION_PENALTY

            info["assignment_success"] = False

        # ------------------------------------------------------------------
        # Energy calculation BEFORE advancing simulation
        # ------------------------------------------------------------------

        # Servers currently contain the jobs that will execute during
        # the next simulation interval.
        total_energy = self.energy_model.calculate_total_energy(
            self.data_center.get_servers(),
            SIMULATION_TIME_STEP,
        )

        # Renewable availability at the beginning of the interval.
        renewable_availability = (
            self.renewable_model.get_renewable_availability(
                self.current_time
            )
        )

        # Energy not covered by renewable energy.
        grid_energy = total_energy * (
            1.0 - renewable_availability
        )

        # Scale energy only for the RL reward.
        scaled_grid_energy = (
            grid_energy * ENERGY_REWARD_SCALE
        )

        scaled_renewable_energy = (
            renewable_availability
            * total_energy
            * ENERGY_REWARD_SCALE
        )

        # Penalize grid energy.
        reward -= (
            ENERGY_PENALTY_WEIGHT
            * scaled_grid_energy
        )

        # Reward energy consumption when renewable availability is high.
        reward += (
            RENEWABLE_REWARD_WEIGHT
            * scaled_renewable_energy
        )

        # Physical energy values remain in kWh.
        info["energy_kwh"] = total_energy
        info["renewable_availability"] = renewable_availability
        info["grid_energy_kwh"] = grid_energy

        # ------------------------------------------------------------------
        # Advance simulation
        # ------------------------------------------------------------------

        completed_jobs = self.data_center.advance_time(
            SIMULATION_TIME_STEP
        )

        # DataCenter is authoritative for simulation time.
        self.current_time = self.data_center.current_time

        info["completed_jobs"] = len(completed_jobs)

        # ------------------------------------------------------------------
        # Deadline evaluation
        # ------------------------------------------------------------------

        completion_records = (
            self.data_center.get_completion_records()
        )

        # Only inspect records created during this step.
        new_completion_records = completion_records[
            previous_completion_count:
        ]

        deadline_violations = [
            record
            for record in new_completion_records
            if record["deadline_violated"]
        ]

        if deadline_violations:

            reward -= (
                DEADLINE_PENALTY_WEIGHT
                * len(deadline_violations)
            )

        info["completed_job_records"] = new_completion_records

        info["deadline_violations"] = len(
            deadline_violations
        )

        # ------------------------------------------------------------------
        # Move to next job
        # ------------------------------------------------------------------

        # Only advance to the next job if assignment succeeded.
        #
        # If assignment failed, keep the same job. The simulation has still
        # advanced by one second, allowing resources to become available.
        assignment_success = info.get(
            "assignment_success",
            False,
        )

        if assignment_success:
            self.current_job_index += 1

        # ------------------------------------------------------------------
        # Episode termination
        # ------------------------------------------------------------------

        terminated = False
        truncated = False

        # All jobs have been assigned. There may still be jobs running
        # because execution is concurrent.
        if self.current_job_index >= len(self.jobs):

            (
                drain_reward,
                drain_energy,
                drain_deadline_violations,
                drain_records,
            ) = self._drain_running_jobs()

            reward += drain_reward

            info["drain_energy_kwh"] = drain_energy

            info["drain_deadline_violations"] = (
                drain_deadline_violations
            )

            info["drain_completion_records"] = (
                drain_records
            )

            terminated = True

        # ------------------------------------------------------------------
        # Build next observation
        # ------------------------------------------------------------------

        observation = self._build_observation()

        return (
            observation,
            reward,
            terminated,
            truncated,
            info,
        )

    # ----------------------------------------------------------------------
    # Drain remaining jobs
    # ----------------------------------------------------------------------

    def _drain_running_jobs(self):
        """
        Continue advancing the simulation until all running jobs complete.

        This is used after the final job has been assigned so that concurrent
        jobs can finish and their completion/deadline records are included.
        """

        total_drain_reward = 0.0
        total_energy = 0.0
        total_deadline_violations = 0
        completed_records = []

        while self.data_center.running_jobs:

            previous_completion_count = len(
                self.data_center.get_completion_records()
            )

            # --------------------------------------------------------------
            # Calculate energy BEFORE advancing the interval.
            # --------------------------------------------------------------

            interval_energy = (
                self.energy_model.calculate_total_energy(
                    self.data_center.get_servers(),
                    SIMULATION_TIME_STEP,
                )
            )

            renewable_availability = (
                self.renewable_model.get_renewable_availability(
                    self.current_time
                )
            )

            grid_energy = (
                interval_energy
                * (1.0 - renewable_availability)
            )

            total_energy += interval_energy

            # Grid-energy penalty.
            total_drain_reward -= (
                ENERGY_PENALTY_WEIGHT
                * grid_energy
                * ENERGY_REWARD_SCALE
            )

            # Renewable-energy reward.
            total_drain_reward += (
                RENEWABLE_REWARD_WEIGHT
                * renewable_availability
                * interval_energy
                * ENERGY_REWARD_SCALE
            )

            # --------------------------------------------------------------
            # Advance simulation.
            # --------------------------------------------------------------

            self.data_center.advance_time(
                SIMULATION_TIME_STEP
            )

            self.current_time = self.data_center.current_time

            # --------------------------------------------------------------
            # Collect newly completed jobs.
            # --------------------------------------------------------------

            completion_records = (
                self.data_center.get_completion_records()
            )

            new_records = completion_records[
                previous_completion_count:
            ]

            for record in new_records:

                completed_records.append(record)

                if record["deadline_violated"]:

                    total_deadline_violations += 1

                    total_drain_reward -= (
                        DEADLINE_PENALTY_WEIGHT
                    )

        return (
            total_drain_reward,
            total_energy,
            total_deadline_violations,
            completed_records,
        )

    # ----------------------------------------------------------------------
    # Observation
    # ----------------------------------------------------------------------

    def _build_observation(self):
        """
        Construct the current RL observation.
        """

        servers = self.data_center.get_servers()

        # Server utilization methods return percentages from 0-100.
        # Normalize to 0-1 for the RL observation.
        cpu_utils = [
            server.get_cpu_utilization() / 100.0
            for server in servers
        ]

        mem_utils = [
            server.get_memory_utilization() / 100.0
            for server in servers
        ]

        # --------------------------------------------------------------
        # Current job information
        # --------------------------------------------------------------

        if self.current_job_index < len(self.jobs):

            job = self.jobs[self.current_job_index]

            job_cpu = job.cpu_required
            job_mem = job.memory_required
            job_exec = job.execution_time
            job_deadline = job.deadline

        else:

            # No current job remains.
            job_cpu = 0.0
            job_mem = 0.0
            job_exec = 0.0
            job_deadline = 0.0

        # Renewable availability is always in [0, 1].
        renewable = (
            self.renewable_model.get_renewable_availability(
                self.current_time
            )
        )

        # --------------------------------------------------------------
        # Final observation vector
        # --------------------------------------------------------------

        obs = np.array(
            cpu_utils
            + mem_utils
            + [
                renewable,
                job_cpu,
                job_mem,
                job_exec,
                job_deadline,
                self.current_time,
            ],
            dtype=np.float32,
        )

        return obs