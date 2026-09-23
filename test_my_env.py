"""
test_my_env.py

TEMPORARY standalone test runner for GreenSchedEnv, using mock_dependencies.py
in place of Person A's not-yet-pushed environment/datacenter.py etc.

Run from the GreenSched project root:

    python test_my_env.py

DELETE this file (and mock_dependencies.py) once Person A's real
DataCenter/EnergyModel/RenewableEnergyModel/generate_jobs are in the repo,
and re-test rl/datacenter_env.py against the real imports instead.
"""

import sys
import types

# ---------------------------------------------------------------------------
# Inject the mocks into the module names rl/datacenter_env.py actually
# imports from, so we don't have to touch datacenter_env.py itself at all.
# ---------------------------------------------------------------------------
import mock_dependencies as mocks

env_module = types.ModuleType("environment")
server_module = types.ModuleType("environment.server")
server_module.Server = mocks.Server
datacenter_module = types.ModuleType("environment.datacenter")
datacenter_module.DataCenter = mocks.DataCenter

sim_module = types.ModuleType("simulation")
job_generator_module = types.ModuleType("simulation.job_generator")
job_generator_module.generate_jobs = mocks.generate_jobs
renewable_module = types.ModuleType("simulation.renewable_model")
renewable_module.RenewableEnergyModel = mocks.RenewableEnergyModel
energy_module = types.ModuleType("simulation.energy_model")
energy_module.EnergyModel = mocks.EnergyModel

sys.modules["environment"] = env_module
sys.modules["environment.server"] = server_module
sys.modules["environment.datacenter"] = datacenter_module
sys.modules["simulation"] = sim_module
sys.modules["simulation.job_generator"] = job_generator_module
sys.modules["simulation.renewable_model"] = renewable_module
sys.modules["simulation.energy_model"] = energy_module

# ---------------------------------------------------------------------------
# Now import the real environment - it will pick up the mocked modules above
# ---------------------------------------------------------------------------
from rl.datacenter_env import GreenSchedEnv  # noqa: E402


def run_smoke_test():
    print("=" * 60)
    print("GreenSchedEnv smoke test (against MOCK dependencies)")
    print("=" * 60)

    env = GreenSchedEnv(num_servers=5, jobs_per_episode=20, seed=42)

    obs, info = env.reset()
    print(f"\nreset() OK")
    print(f"  observation shape: {obs.shape}  (expected: {env.observation_space.shape})")
    print(f"  observation: {obs}")

    print(f"\nRunning a full episode with random actions...")
    total_reward = 0.0
    steps = 0
    terminated = False
    truncated = False

    while not (terminated or truncated):
        action = env.action_space.sample()
        obs, reward, terminated, truncated, info = env.step(action)
        total_reward += reward
        steps += 1

    print(f"  episode finished after {steps} steps")
    print(f"  total reward: {total_reward:.4f}")
    print(f"\n{'PASS' if steps == 20 else 'CHECK'}: expected 20 steps (jobs_per_episode), got {steps}")

    print("\n" + "=" * 60)
    print("Smoke test complete. Remember: reward numbers here are NOT")
    print("meaningful - they're against a deliberately simplified mock.")
    print("Re-run this same test against the real DataCenter once it lands.")
    print("=" * 60)


if __name__ == "__main__":
    run_smoke_test()
