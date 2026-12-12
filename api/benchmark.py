"""Load the packaged Phase 5C snapshot and hash-verified local checkpoints."""

import json
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from pathlib import Path


DEMO_ROOT = Path(__file__).resolve().parents[1] / "demo"
CONFIRMATION_ROOT = DEMO_ROOT / "confirmation"
CHECKPOINT_ROOT = DEMO_ROOT / "checkpoints"


def study_manifest(root=CONFIRMATION_ROOT):
    raw = (root / "study.json").read_bytes()
    return json.loads(raw), sha256(raw).hexdigest()


def confirmation_results(root=CONFIRMATION_ROOT):
    manifest, digest = study_manifest(root)
    snapshot = json.loads((root / "dashboard.json").read_bytes())
    if snapshot["study_sha256"] != digest:
        raise ValueError("Archived dashboard results and study manifest differ")
    expected = {entry["policy"] for entry in manifest["models"]}
    actual = {f'{row["family"]}_seed_{row["seed"]}' for row in snapshot["rows"]}
    if actual != expected or len(actual) != len(snapshot["rows"]):
        raise ValueError("Archived dashboard results are incomplete")
    return snapshot


def checkpoint_bytes(policy, algorithm):
    study, _ = study_manifest()
    entry = next((item for item in study["models"] if item["policy"] == policy), None)
    if entry is None or entry["algorithm"] != algorithm:
        raise ValueError("The checkpoint is absent from the bundled study manifest")
    data = (CHECKPOINT_ROOT / f"{policy}.zip").read_bytes()
    if sha256(data).hexdigest() != entry["checkpoint_sha256"]:
        raise ValueError("Checkpoint integrity check failed")
    return data


@lru_cache(maxsize=9)
def _load_checkpoint(data, algorithm):
    import torch
    from stable_baselines3 import DQN, PPO

    torch.set_num_threads(1)
    model_type = {"ppo": PPO, "dqn": DQN}[algorithm]
    return model_type.load(BytesIO(data), device="cpu")


def load_checkpoint(policy, algorithm):
    return _load_checkpoint(checkpoint_bytes(policy, algorithm), algorithm)
