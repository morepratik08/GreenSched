"""Gymnasium adapter for the shared GreenSched simulator."""

from collections import Counter

import gymnasium as gym
import numpy as np
from gymnasium import spaces

from environment.datacenter import DataCenter
from environment.server import Server
from schedulers.edf import EarliestDeadlineFirstScheduler
from simulation.energy_model import EnergyModel
from simulation.job_generator import generate_jobs
from simulation.renewable_model import RenewableEnergyModel
from simulation.simulator import Simulation


ASSIGNMENT_REWARD = 0.5
ENERGY_REWARD_SCALE = 1000.0
ENERGY_PENALTY_WEIGHT = 1.0
DEADLINE_PENALTY_WEIGHT = 5.0
INVALID_ACTION_PENALTY = -1.0
COMPLETION_REWARD = 0.5
UNFINISHED_JOB_PENALTY = 5.0
DEADLINE_NORMALIZATION_SECONDS = 180.0
QUEUE_NORMALIZATION_JOBS = 50.0


class GreenSchedEnv(gym.Env):
    """Choose a FIFO placement or control only timing with ``edf_timing=True``.

    The observation contains server utilization, renewable availability,
    queued job resource requirements and absolute deadline, and simulation time.
    Work and progress are internal to the simulator.
    """

    metadata = {"render_modes": []}

    def __init__(
        self,
        num_servers=5,
        cpu_capacity=100,
        memory_capacity=16,
        jobs_per_episode=50,
        seed=None,
        *,
        arrival_interval=1,
        horizon=None,
        renewable_model=None,
        service_rate=None,
        edf_timing=False,
        episode_factory=None,
        dispatch_guard=None,
        queue_features=False,
        context_features=False,
    ):
        super().__init__()
        if dispatch_guard is not None and not edf_timing:
            raise ValueError("The dispatch guard requires EDF timing mode")
        if (queue_features or context_features) and not edf_timing:
            raise ValueError("Queue and context features require EDF timing mode")
        self.num_servers = num_servers
        self.cpu_capacity = cpu_capacity
        self.memory_capacity = memory_capacity
        self.jobs_per_episode = jobs_per_episode
        self.arrival_interval = arrival_interval
        self.horizon = horizon
        self._initial_seed = seed
        self._service_rate = service_rate
        self._episode_factory = episode_factory
        self._edf = EarliestDeadlineFirstScheduler() if edf_timing else None
        self._dispatch_guard = dispatch_guard
        self._queue_features = queue_features
        self._context_features = context_features
        self._candidate = None

        # Two resource utilizations per server, plus five global/job values.
        self.observation_space = spaces.Box(
            low=0.0, high=np.inf,
            shape=(2 * num_servers + 5 + (2 if queue_features else 0) + (5 if context_features else 0),),
            dtype=np.float32,
        )
        self.wait_action = 1 if edf_timing else num_servers
        self.action_space = spaces.Discrete(self.wait_action + 1)
        self.renewable_model = (
            RenewableEnergyModel() if renewable_model is None else renewable_model
        )
        self.energy_model = EnergyModel()
        self.simulation = None

    @property
    def data_center(self):
        return self.simulation.data_center

    @property
    def jobs(self):
        return self.simulation.jobs

    @property
    def current_time(self):
        return self.simulation.current_time

    @property
    def dispatch_request(self):
        """The observable job in the current feasible EDF dispatch decision."""
        if self._candidate is None:
            return None
        return self.simulation.pending_request(self._candidate.job_id)

    def reset(self, *, seed=None, options=None):
        workload_seed = self._initial_seed if seed is None else seed
        super().reset(seed=workload_seed)
        self._initial_seed = None
        if workload_seed is None:
            workload_seed = int(self.np_random.integers(2**32))

        if not options and self._episode_factory is not None:
            options = self._episode_factory(workload_seed)
        episode = options or {}
        self.workload_source = episode.get("workload_source", "replay" if "jobs" in episode else "synthetic")
        first_server_id = 1 if self._edf is not None else 0
        servers = [
            Server(i, self.cpu_capacity, self.memory_capacity)
            for i in range(first_server_id, first_server_id + self.num_servers)
        ]
        if "jobs" in episode:
            jobs = episode["jobs"]
        else:
            jobs = generate_jobs(
                self.jobs_per_episode, seed=workload_seed, arrival_interval=self.arrival_interval,
            )
        self.simulation = Simulation(
            DataCenter(servers, service_rate=self._service_rate, runtime_model=episode.get("runtime_model")),
            None, jobs, episode.get("renewable_model", self.renewable_model), self.energy_model,
            horizon=episode.get("horizon", self.horizon),
        )
        self._guard_overrides = Counter()
        self._update_candidate()
        return self._build_observation(), {"workload_source": self.workload_source}

    def step(self, action):
        if not self.action_space.contains(action):
            raise ValueError(f"Action {action} is outside the action space")

        if self.simulation.finished:
            if self.simulation.horizon == 0:
                results = self._episode_results()
                reward = -UNFINISHED_JOB_PENALTY * results["unresolved_jobs"] if self._edf is not None else 0.0
                return self._build_observation(), reward, True, False, {
                    "episode_results": results,
                    "workload_source": self.workload_source,
                }
            raise RuntimeError("Reset the environment before stepping a finished episode")

        if self._edf is None:
            server_id = None if action == self.wait_action else int(action)
            info = self.simulation.step(server_id)
        elif self._candidate is None:
            info = self.simulation.step()
        else:
            wait = action == self.wait_action
            reason = None
            if wait and self._dispatch_guard is not None:
                reason = self._dispatch_guard.override_reason(self.dispatch_request, self.current_time)
                if reason is not None:
                    self._guard_overrides[reason] += 1
                    wait = False
            server_id = None if wait else self._candidate.server_id
            info = self.simulation.step(server_id, job_id=self._candidate.job_id)
            if reason is not None:
                info["guard_override_reason"] = reason

        self._update_candidate()
        reward = self._reward(info)

        terminated = truncated = False
        if self.simulation.finished:
            # The fixed horizon is a terminal state for the timing objective.
            truncated = self._edf is None and self.simulation.has_unfinished_jobs
            terminated = not truncated
            info["episode_results"] = self._episode_results()
            if self._edf is not None:
                reward -= UNFINISHED_JOB_PENALTY * info["episode_results"]["unresolved_jobs"]
        info["workload_source"] = self.workload_source
        return self._build_observation(), reward, terminated, truncated, info

    def _episode_results(self):
        results = self.simulation.get_results()
        if self._dispatch_guard is not None:
            results.update({
                "guard_overrides": self._guard_overrides.total(),
                "guard_deadline_overrides": self._guard_overrides["deadline"],
                "guard_queue_age_overrides": self._guard_overrides["queue_age"],
            })
        return results

    def _update_candidate(self):
        if self._edf is not None and not self.simulation.finished:
            self._candidate = self.simulation.scheduler_decision(self._edf)
        else:
            self._candidate = None

    def _reward(self, info):
        reward = -ENERGY_REWARD_SCALE * ENERGY_PENALTY_WEIGHT * info["grid_energy_kwh"]
        reward -= DEADLINE_PENALTY_WEIGHT * info["deadline_violations"]
        if self._edf is not None:
            return reward + COMPLETION_REWARD * info["completed_jobs"]

        if info["assignment_success"]:
            reward += ASSIGNMENT_REWARD
        if not info["valid_action"]:
            reward += INVALID_ACTION_PENALTY
        return reward

    def _build_observation(self):
        servers = self.data_center.get_servers()
        cpu_utilization = [server.get_cpu_utilization() / 100.0 for server in servers]
        memory_utilization = [server.get_memory_utilization() / 100.0 for server in servers]
        time_feature = self.current_time
        job_values = [0.0, 0.0, 0.0]
        if self._edf is not None:
            time_feature = self.current_time / max(1.0, self.simulation.horizon)
            request = self.dispatch_request
            if request is not None:
                job_values = [
                    request.cpu_required / self.cpu_capacity,
                    request.memory_required / self.memory_capacity,
                    max(0.0, request.absolute_deadline - self.current_time) / DEADLINE_NORMALIZATION_SECONDS,
                ]
        else:
            request = self.simulation.current_request
            if request is not None:
                job_values = [request.cpu_required, request.memory_required, request.absolute_deadline]
        values = cpu_utilization + memory_utilization + [self.simulation.renewable_availability] + job_values + [time_feature]
        if self._queue_features:
            queued, oldest_wait = self.simulation.queue_summary()
            values.extend((queued / QUEUE_NORMALIZATION_JOBS, oldest_wait / DEADLINE_NORMALIZATION_SECONDS))
        if self._context_features:
            request = self.dispatch_request
            time_left = max(0, self.simulation.horizon - self.current_time)
            outlook = self.simulation.renewable_model.get_renewable_availability(self.current_time + min(5, time_left))
            runtime_model = self.data_center.runtime_model
            runtime = None
            if request is not None and runtime_model is not None:
                runtime = runtime_model.estimate_runtime(request, self.data_center.get_server(self._candidate.server_id))
            running = self.data_center.get_running_runtime_estimates()
            earliest_finish = min((row["estimated_remaining_time"] for row in running
                                   if row["estimated_remaining_time"] is not None), default=0)
            values.extend((outlook, time_left / DEADLINE_NORMALIZATION_SECONDS,
                           (self.current_time - request.arrival_time) / DEADLINE_NORMALIZATION_SECONDS if request else 0,
                           (runtime or 0) / DEADLINE_NORMALIZATION_SECONDS,
                           earliest_finish / DEADLINE_NORMALIZATION_SECONDS))
        return np.array(values, dtype=np.float32)
