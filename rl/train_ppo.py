"""
rl/train_ppo.py

Trains a PPO agent on GreenSchedEnv and saves the resulting policy.

Owned by: Person B (RL & Evaluation track)
Per COLLABORATION_PLAN.md, Sections 17-20.

Usage:
    python -m rl.train_ppo

This imports the REAL environment.* / simulation.* modules (not mocks) -
it will only run once Person A's DataCenter, RenewableEnergyModel,
EnergyModel, and generate_jobs are implemented and pushed.
"""

import os
from datetime import datetime

from stable_baselines3 import PPO
from stable_baselines3.common.monitor import Monitor
from stable_baselines3.common.utils import set_random_seed

from rl.datacenter_env import GreenSchedEnv


# ---------------------------------------------------------------------------
# Config - kept as simple constants for now. Move to argparse/a config file
# later only if you find yourself needing to sweep multiple settings.
# ---------------------------------------------------------------------------
SEED = 42
NUM_SERVERS = 5
CPU_CAPACITY = 100
MEMORY_CAPACITY = 16
JOBS_PER_EPISODE = 50

TOTAL_TIMESTEPS = 200_000  # start small (e.g. 20_000) for a quick first run,
                            # increase once you've confirmed training behaves

MODELS_DIR = "models"
LOGS_DIR = "logs"


def make_env():
    env = GreenSchedEnv(
        num_servers=NUM_SERVERS,
        cpu_capacity=CPU_CAPACITY,
        memory_capacity=MEMORY_CAPACITY,
        jobs_per_episode=JOBS_PER_EPISODE,
        seed=SEED,
    )
    # Monitor wraps the env to log per-episode reward/length to a CSV file,
    # which you'll want later for the paper's training-curve plot.
    env = Monitor(env, filename=os.path.join(LOGS_DIR, "train_monitor.csv"))
    return env


def _progress_bar_available():
    try:
        import tqdm  # noqa: F401
        import rich  # noqa: F401
        return True
    except ImportError:
        return False


def _tensorboard_available():
    try:
        import tensorboard  # noqa: F401
        return True
    except ImportError:
        return False


def main():
    os.makedirs(MODELS_DIR, exist_ok=True)
    os.makedirs(LOGS_DIR, exist_ok=True)

    set_random_seed(SEED)

    env = make_env()

    tb_log = LOGS_DIR if _tensorboard_available() else None
    if tb_log is None:
        print("Note: tensorboard not installed, skipping TensorBoard logging "
              "(pip install tensorboard to enable it). Monitor CSV logging "
              "will still work.")

    model = PPO(
        "MlpPolicy",
        env,
        verbose=1,
        seed=SEED,
        tensorboard_log=tb_log,
    )

    print(f"Starting training for {TOTAL_TIMESTEPS} timesteps...")
    show_progress = _progress_bar_available()
    if not show_progress:
        print("Note: tqdm/rich not installed, skipping progress bar "
              "(pip install stable-baselines3[extra] to enable it).")
    model.learn(total_timesteps=TOTAL_TIMESTEPS, progress_bar=show_progress)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    save_path = os.path.join(MODELS_DIR, f"ppo_greensched_{timestamp}")
    model.save(save_path)
    print(f"Training complete. Model saved to: {save_path}.zip")

    # Also save a stable "latest" copy so evaluate_ppo.py doesn't need to
    # know the timestamped filename.
    latest_path = os.path.join(MODELS_DIR, "ppo_greensched_latest")
    model.save(latest_path)
    print(f"Also saved as: {latest_path}.zip")


if __name__ == "__main__":
    main()
