"""Train or resume PPO or DQN for EDF timing on synthetic and Borg workloads."""

import argparse
import hashlib
import json
import subprocess
import sys
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
from io import BytesIO
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import torch
from stable_baselines3 import DQN, PPO
from stable_baselines3.common.callbacks import CheckpointCallback
from stable_baselines3.common.monitor import Monitor

from rl.datacenter_env import GreenSchedEnv
from evaluation.confirmation import save_json
from rl.training_workloads import TrainingWorkloads
from schedulers.dispatch_guard import DispatchGuard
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


class UpdateTimer:
    update_seconds = 0.0

    def train(self, *args, **kwargs):
        start = perf_counter()
        super().train(*args, **kwargs)
        self.update_seconds += perf_counter() - start


class TimedPPO(UpdateTimer, PPO):
    pass


class TimedDQN(UpdateTimer, DQN):
    pass


class VerifiedCheckpoint(CheckpointCallback):
    def __init__(self, *args, configuration, **kwargs):
        super().__init__(*args, **kwargs)
        self.configuration = configuration

    def _on_step(self):
        proceed = super()._on_step()
        if self.n_calls % self.save_freq == 0:
            model = Path(self._checkpoint_path(extension="zip"))
            buffer = Path(self._checkpoint_path("replay_buffer_", extension="pkl")) if self.save_replay_buffer else None
            record_checkpoint(model, buffer, self.configuration, self.num_timesteps)
        return proceed


ALGORITHMS = {"ppo": TimedPPO, "dqn": TimedDQN}
VARIANTS = ("standard", "guarded", "guarded_augmented")


def positive_int(text):
    result = int(text)
    if result < 1:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return result


def cli_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timesteps", type=positive_int, default=50_000, help="Additional steps for a resumed run")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--algorithm", choices=ALGORITHMS, default="ppo")
    parser.add_argument("--variant", choices=VARIANTS, default="standard")
    parser.add_argument("--queue-features", action=argparse.BooleanOptionalAction, default=None)
    parser.add_argument("--extended-borg", action=argparse.BooleanOptionalAction, default=None)
    parser.add_argument("--context-features", action="store_true", help="Train with forecast and runtime context")
    parser.add_argument("--synthetic-hardware", action="store_true", help="Use synthetic hardware episodes")
    parser.add_argument("--trace", type=Path, default=Path("results/borg_workloads/train.json"))
    parser.add_argument("--output", type=Path, help="New run directory for checkpoints, metrics and metadata")
    parser.add_argument("--device", choices=("cpu", "cuda", "auto"), default="cpu")
    parser.add_argument("--cpu-threads", type=positive_int, default=1)
    parser.add_argument("--checkpoint-every", type=positive_int, default=10_000)
    parser.add_argument("--resume", type=Path, help="Continue from a compatible model or periodic checkpoint")
    parser.add_argument("--resume-replay-buffer", type=Path, help="Matching saved replay buffer for DQN resume")
    args = parser.parse_args()
    if args.resume and args.algorithm == "dqn" and not args.resume_replay_buffer:
        parser.error("Resuming DQN requires --resume-replay-buffer")
    if args.resume_replay_buffer and (not args.resume or args.algorithm != "dqn"):
        parser.error("--resume-replay-buffer requires --resume with DQN")
    augmented = args.variant == "guarded_augmented"
    args.queue_features = augmented if args.queue_features is None else args.queue_features
    args.extended_borg = (augmented and not args.synthetic_hardware) if args.extended_borg is None else args.extended_borg
    if args.synthetic_hardware and args.extended_borg:
        parser.error("Extended Borg episodes require fixed-rate training")
    return args


def source_sha256(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def checkpoint_manifest(path):
    return path.with_suffix(path.suffix + ".json")


def record_checkpoint(model, buffer, configuration, timesteps):
    save_json(checkpoint_manifest(model), {
        "configuration": configuration, "timesteps": timesteps,
        "checkpoint_sha256": source_sha256(model), "buffer_sha256": source_sha256(buffer) if buffer else None,
    })


def checked_artifact(path, expected_digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError(f"Checkpoint artifact differs from its manifest: {path.name}")
    return BytesIO(data)


def read_resume(args, configuration):
    manifest = json.loads(checkpoint_manifest(args.resume).read_text(encoding="utf-8"))
    if manifest["configuration"] != configuration:
        raise ValueError("Resume requires the original work, policy and observation settings")
    model = checked_artifact(args.resume, manifest["checkpoint_sha256"])
    buffer = checked_artifact(args.resume_replay_buffer, manifest["buffer_sha256"]) if args.resume_replay_buffer else None
    return model, buffer, manifest["timesteps"]


def git_revision(root):
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, check=False,
        )
    except FileNotFoundError:
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def record_run(args, env, model, output, previous_steps, rollout_seed, elapsed, guard):
    root = Path(__file__).resolve().parents[1]
    code_paths = ("rl", "simulation", "environment", "schedulers", "evaluation")
    source_files = sorted(path for folder in code_paths for path in (root / folder).glob("*.py"))
    steps = model.num_timesteps - previous_steps
    metadata = {
        "decision_mode": "edf_timing",
        "algorithm": args.algorithm,
        "variant": args.variant,
        "dispatch_guard": asdict(guard) if guard is not None else None,
        "queue_features": args.queue_features,
        "extended_borg": args.extended_borg,
        "context_features": args.context_features,
        "synthetic_hardware": args.synthetic_hardware,
        "seed": args.seed,
        "rollout_seed": rollout_seed,
        "device": str(model.device),
        "cpu_threads": args.cpu_threads,
        "trace": None if args.synthetic_hardware else {
            "path": args.trace.as_posix(), "sha256": source_sha256(args.trace), "split": "train",
        },
        "checkpoint_sha256": source_sha256(output / "model.zip"),
        "resume_from": args.resume.as_posix() if args.resume is not None else None,
        "resume_replay_buffer": args.resume_replay_buffer.as_posix() if args.resume_replay_buffer else None,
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
        "versions": {"python": sys.version.split()[0], **{
            name: version(name) for name in ("stable-baselines3", "gymnasium", "torch", "numpy")
        }},
        "git_head": git_revision(root),
        "source_sha256": {path.relative_to(root).as_posix(): source_sha256(path) for path in source_files},
    }
    parameters = ("n_steps", "batch_size", "n_epochs", "gamma", "learning_rate") if args.algorithm == "ppo" else (
        "buffer_size", "batch_size", "learning_starts", "gradient_steps", "target_update_interval",
        "exploration_fraction", "exploration_initial_eps", "exploration_final_eps", "gamma", "learning_rate",
    )
    metadata[args.algorithm] = {name: getattr(model, name) for name in parameters}
    if args.algorithm == "dqn":
        metadata["dqn"]["train_freq"] = model.train_freq.frequency
    save_json(output / "run.json", metadata)
    return metadata


def main():
    args = cli_args()
    if not args.synthetic_hardware and not args.trace.is_file():
        raise SystemExit(f"Borg training data missing: {args.trace}. Run python -m evaluation.borg_workloads first.")
    guard = DispatchGuard() if args.variant != "standard" else None
    trace = None if args.synthetic_hardware else TraceWorkload.load(args.trace)
    workloads = TrainingWorkloads(trace, extended_borg=args.extended_borg, synthetic_hardware=args.synthetic_hardware)
    configuration = {
        "algorithm": args.algorithm, "variant": args.variant, "queue_features": args.queue_features,
        "extended_borg": args.extended_borg, "context_features": args.context_features,
        "synthetic_hardware": args.synthetic_hardware, "guard": asdict(guard) if guard else None,
        "trace_sha256": source_sha256(args.trace) if trace else None,
    }
    resume = read_resume(args, configuration) if args.resume else None
    if args.device == "cuda" and not torch.cuda.is_available():
        raise SystemExit("CUDA is unavailable. Use --device cpu.")
    torch.set_num_threads(args.cpu_threads)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output = args.output or Path("results") / args.algorithm / f"{args.variant}_seed_{args.seed}_{stamp}"
    if output.exists() and any(output.iterdir()):
        raise SystemExit(f"Choose an empty --output directory to preserve the existing run: {output}")
    output.mkdir(parents=True, exist_ok=True)

    env = TimedMonitor(
        GreenSchedEnv(
            edf_timing=True, episode_factory=workloads, dispatch_guard=guard, queue_features=args.queue_features,
            context_features=args.context_features,
        ), str(output / "train.monitor.csv"),
    )
    try:
        algorithm = ALGORITHMS[args.algorithm]
        if resume is not None:
            model_file, buffer, timesteps = resume
            model = algorithm.load(model_file, env=env, device=args.device, seed=args.seed)
            if model.num_timesteps != timesteps:
                raise ValueError("Resume checkpoint step count differs from its manifest")
            if buffer is not None:
                model.load_replay_buffer(buffer)
        else:
            parameters = {"n_steps": 512, "n_epochs": 5} if args.algorithm == "ppo" else {
                "learning_rate": 0.0003, "buffer_size": 32_768, "learning_starts": 1024, "train_freq": 4,
                "gradient_steps": 1, "target_update_interval": 1024, "exploration_fraction": 0.25,
                "exploration_final_eps": 0.05,
            }
            model = algorithm("MlpPolicy", env, device=args.device, seed=args.seed,
                              batch_size=64, gamma=0.995, verbose=1, **parameters)
        previous_steps = model.num_timesteps
        rollout_seed = args.seed
        if args.resume is not None:
            rollout_seed = (args.seed + previous_steps + 1) % 2**32
            model.set_random_seed(rollout_seed)
        model.update_seconds = 0.0
        callbacks = VerifiedCheckpoint(
            save_freq=args.checkpoint_every, save_path=str(output / "checkpoints"), name_prefix=args.algorithm,
            save_replay_buffer=args.algorithm == "dqn", configuration=configuration,
        )
        print(f"Training {args.algorithm.upper()} ({args.variant}), seed {args.seed}, on {model.device} "
              f"for {args.timesteps} steps, output {output}", flush=True)
        start = perf_counter()
        model.learn(
            total_timesteps=args.timesteps, callback=callbacks,
            reset_num_timesteps=args.resume is None, log_interval=20,
        )
        elapsed = perf_counter() - start
        model.save(output / "model")
        buffer = None
        if args.algorithm == "dqn":
            buffer = output / "replay_buffer.pkl"
            model.save_replay_buffer(buffer)
        record_checkpoint(output / "model.zip", buffer, configuration, model.num_timesteps)
        summary = record_run(args, env, model, output, previous_steps, rollout_seed, elapsed, guard)
        print(f"Completed {summary['steps_this_run']} steps in {elapsed:.1f} s "
              f"({summary['steps_per_second']:.0f} steps/s)", flush=True)
    finally:
        env.close()


if __name__ == "__main__":
    main()
