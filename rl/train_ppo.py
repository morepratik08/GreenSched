"""Train or resume the EDF timing policy using synthetic and Borg workloads."""

import argparse
import hashlib
import json
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import torch
from stable_baselines3 import PPO
from stable_baselines3.common.callbacks import CheckpointCallback
from stable_baselines3.common.monitor import Monitor

from rl.datacenter_env import GreenSchedEnv
from rl.training_workloads import TrainingWorkloads
from simulation.trace_workload import TraceWorkload


class TimedMonitor(Monitor):
    def __init__(self, env, filename):
        super().__init__(env, filename=filename, info_keywords=("workload_source",))
        self.simulator_seconds = 0.0
        self.steps_by_workload = Counter()

    def reset(self, **kwargs):
        start = perf_counter()
        result = super().reset(**kwargs)
        self.simulator_seconds += perf_counter() - start
        return result

    def step(self, action):
        start = perf_counter()
        result = super().step(action)
        self.simulator_seconds += perf_counter() - start
        self.steps_by_workload[result[-1]["workload_source"]] += 1
        return result


class TimedPPO(PPO):
    update_seconds = 0.0

    def train(self):
        start = perf_counter()
        super().train()
        self.update_seconds += perf_counter() - start


def positive_int(text):
    result = int(text)
    if result < 1:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return result


def cli_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timesteps", type=positive_int, default=50_000, help="Additional steps for a resumed run")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--trace", type=Path, default=Path("results/borg_workloads/train.json"))
    parser.add_argument("--output", type=Path, help="New run directory for checkpoints, metrics and metadata")
    parser.add_argument("--device", choices=("cpu", "cuda", "auto"), default="cpu")
    parser.add_argument("--cpu-threads", type=positive_int, default=1)
    parser.add_argument("--checkpoint-every", type=positive_int, default=10_000)
    parser.add_argument("--resume", type=Path, help="Continue from a compatible model or periodic checkpoint")
    return parser.parse_args()


def source_sha256(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def git_revision(root):
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, check=False,
        )
    except FileNotFoundError:
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def record_run(args, env, model, output, previous_steps, rollout_seed, elapsed):
    root = Path(__file__).resolve().parents[1]
    code_paths = ("rl", "simulation", "environment", "schedulers", "evaluation")
    source_files = sorted(path for folder in code_paths for path in (root / folder).glob("*.py"))
    steps = model.num_timesteps - previous_steps
    metadata = {
        "decision_mode": "edf_timing",
        "seed": args.seed,
        "rollout_seed": rollout_seed,
        "device": str(model.device),
        "cpu_threads": args.cpu_threads,
        "trace": {"path": args.trace.as_posix(), "sha256": source_sha256(args.trace), "split": "train"},
        "resume_from": args.resume.as_posix() if args.resume is not None else None,
        "steps_before_run": previous_steps,
        "requested_steps": args.timesteps,
        "steps_this_run": steps,
        "total_model_steps": model.num_timesteps,
        "steps_by_workload": dict(env.steps_by_workload),
        "training_seconds": elapsed,
        "simulator_seconds": env.simulator_seconds,
        "model_update_seconds": model.update_seconds,
        "other_training_seconds": max(0.0, elapsed - env.simulator_seconds - model.update_seconds),
        "steps_per_second": steps / elapsed,
        "ppo": {
            "n_steps": model.n_steps, "batch_size": model.batch_size, "n_epochs": model.n_epochs,
            "gamma": model.gamma, "learning_rate": model.learning_rate,
        },
        "versions": {"python": sys.version.split()[0], **{
            name: version(name) for name in ("stable-baselines3", "gymnasium", "torch", "numpy")
        }},
        "git_head": git_revision(root),
        "source_sha256": {path.relative_to(root).as_posix(): source_sha256(path) for path in source_files},
    }
    (output / "run.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return metadata


def main():
    args = cli_args()
    if not args.trace.is_file():
        raise SystemExit(f"Borg training data missing: {args.trace}. Run python -m evaluation.borg_workloads first.")
    workloads = TrainingWorkloads(TraceWorkload.load(args.trace))
    if args.device == "cuda" and not torch.cuda.is_available():
        raise SystemExit("CUDA is unavailable. Use --device cpu.")
    torch.set_num_threads(args.cpu_threads)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output = args.output or Path("results/ppo") / f"seed_{args.seed}_{stamp}"
    if output.exists() and any(output.iterdir()):
        raise SystemExit(f"Choose an empty --output directory to preserve the existing run: {output}")
    output.mkdir(parents=True, exist_ok=True)

    env = TimedMonitor(
        GreenSchedEnv(edf_timing=True, episode_factory=workloads), str(output / "train.monitor.csv"),
    )
    try:
        if args.resume is not None:
            model = TimedPPO.load(args.resume, env=env, device=args.device, seed=args.seed)
        else:
            model = TimedPPO(
                "MlpPolicy", env, device=args.device, seed=args.seed,
                n_steps=512, batch_size=64, n_epochs=5, gamma=0.995, verbose=1,
            )
        previous_steps = model.num_timesteps
        rollout_seed = args.seed
        if args.resume is not None:
            rollout_seed = (args.seed + previous_steps + 1) % 2**32
            model.set_random_seed(rollout_seed)
        model.update_seconds = 0.0
        callbacks = CheckpointCallback(
            save_freq=args.checkpoint_every, save_path=str(output / "checkpoints"), name_prefix="ppo",
        )
        print(f"Training seed {args.seed} on {model.device} for {args.timesteps} steps, output {output}", flush=True)
        start = perf_counter()
        model.learn(
            total_timesteps=args.timesteps, callback=callbacks,
            reset_num_timesteps=args.resume is None, log_interval=20,
        )
        elapsed = perf_counter() - start
        model.save(output / "model")
        summary = record_run(args, env, model, output, previous_steps, rollout_seed, elapsed)
        print(f"Completed {summary['steps_this_run']} steps in {elapsed:.1f} s "
              f"({summary['steps_per_second']:.0f} steps/s)", flush=True)
    finally:
        env.close()


if __name__ == "__main__":
    main()
