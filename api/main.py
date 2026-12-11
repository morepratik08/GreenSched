from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from api.benchmark import TRAINING_ROOT, confirmation_results, load_checkpoint
from evaluation.model_improvement import FAMILIES
from evaluation.ppo_evaluation import HEURISTIC_NAMES, TestCase, evaluate_timing
from evaluation.synthetic_heuristics import SERVER_COUNT
from evaluation.wait_guard_validation import GUARD

from environment.server import Server
from environment.datacenter import DataCenter

from simulation.job_generator import generate_jobs
from simulation.renewable_model import RenewableEnergyModel
from simulation.energy_model import EnergyModel
from simulation.simulator import Simulation

from schedulers.round_robin import RoundRobinScheduler
from schedulers.greedy import GreedyLeastLoadedScheduler
from schedulers.edf import EarliestDeadlineFirstScheduler


app = FastAPI(
    title="GreenSched API",
    description="Backend API for GreenSched simulation",
    version="1.0"
)


# Allow React frontend to communicate with FastAPI
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class WorkloadConfig(BaseModel):
    jobs: int = Field(default=10, ge=0)
    servers: int = Field(default=4, ge=1)
    seed: int = 42
    arrival_interval: float = Field(default=1, ge=0, allow_inf_nan=False)
    horizon: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    renewable_fraction: float | None = Field(default=None, ge=0, le=1)
    deadline_offset: float = Field(default=0, ge=-7, allow_inf_nan=False)
    renewable_threshold: float = Field(default=0.5, ge=0, le=1)
    urgency_margin: float = Field(default=14, ge=0, allow_inf_nan=False)


class SimulationRequest(WorkloadConfig):
    scheduler: str = "round_robin"


class ComparisonRequest(WorkloadConfig):
    jobs: int = Field(default=10, ge=1)
    servers: int = Field(default=SERVER_COUNT, ge=1)
    renewable_threshold: float = Field(default=0.35, ge=0, le=1)
    urgency_margin: float = Field(default=18, ge=0, allow_inf_nan=False)
    model_seed: Literal[42, 43, 44] = 42


@app.get("/")
def root():
    return {
        "message": "GreenSched API is running"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy"
    }


@app.post("/simulate")
def run_simulation(request: SimulationRequest):
    if request.scheduler not in HEURISTIC_NAMES:
        return {
            "error": "Invalid scheduler. Use 'round_robin', 'greedy', 'edf', or 'renewable_edf'."
        }
    return simulate_heuristic(request, request.scheduler, make_jobs(request))


def make_jobs(request):
    return generate_jobs(
        num_jobs=request.jobs,
        seed=request.seed,
        start_job_id=0,
        arrival_interval=request.arrival_interval,
        deadline_offset=request.deadline_offset,
    )

def simulate_heuristic(request, policy, jobs):
    servers = [Server(server_id=i + 1) for i in range(request.servers)]
    schedulers = {
        "round_robin": RoundRobinScheduler(),
        "greedy": GreedyLeastLoadedScheduler(),
        "edf": EarliestDeadlineFirstScheduler(),
        "renewable_edf": EarliestDeadlineFirstScheduler(
            renewable_threshold=request.renewable_threshold, urgency_margin=request.urgency_margin,
        ),
    }
    renewable_model = RenewableEnergyModel(constant_availability=request.renewable_fraction)
    simulation = Simulation(
        data_center=DataCenter(servers),
        scheduler=schedulers[policy],
        jobs=jobs,
        renewable_model=renewable_model,
        energy_model=EnergyModel(),
        horizon=request.horizon,
    )
    return simulation.run() | {"scheduler": policy, "seed": request.seed, "servers": request.servers}


@app.post("/compare")
def compare(request: ComparisonRequest):
    jobs = tuple(make_jobs(request))
    policies = {policy: simulate_heuristic(request, policy, jobs) for policy in HEURISTIC_NAMES}
    unavailable = {}
    if request.servers != SERVER_COUNT:
        unavailable = {family: f"Requires {SERVER_COUNT} servers" for family, _, _ in FAMILIES}
    else:
        case = TestCase(
            "synthetic", "dashboard", "flat" if request.renewable_fraction is not None else "varying",
            request.seed, jobs, policies["edf"]["simulation_time"], request.renewable_fraction,
        )
        for family, algorithm, variant in FAMILIES:
            checkpoint = TRAINING_ROOT / f"{family}_seed_{request.model_seed}" / "model.zip"
            try:
                model = load_checkpoint(checkpoint, algorithm)
            except FileNotFoundError:
                unavailable[family] = "Checkpoint missing"
                continue
            policies[family] = evaluate_timing(
                case, model, dispatch_guard=GUARD, queue_features=variant == "guarded_augmented",
            )
    return {
        "config": request.model_dump() | {"horizon": policies["edf"]["simulation_time"]},
        "policies": policies,
        "unavailable": unavailable,
    }


@app.get("/benchmark/confirmation")
def benchmark_confirmation():
    try:
        return confirmation_results()
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="The Phase 5C benchmark files are missing.") from error


# Phase 2 demo configuration and the first high-load Phase 5C confirmation seed.
REPLAY_CONFIGS = {
    "low_load": {"seed": 100, "arrival_interval": 4},
    "high_load": {"seed": 200, "arrival_interval": 0.75},
}


@app.get("/replays/{scenario}")
def run_saved_replay(scenario: Literal["low_load", "high_load"], model_seed: int = Query(42, ge=42, le=44)):
    config = {
        "jobs": 36,
        "servers": SERVER_COUNT,
        "horizon": 240,
        "deadline_offset": 0,
        "renewable_fraction": None,
        "renewable_threshold": 0.35,
        "urgency_margin": 18,
        **REPLAY_CONFIGS[scenario],
    }
    renewable = RenewableEnergyModel(config["renewable_fraction"])
    return compare(ComparisonRequest(model_seed=model_seed, **config)) | {
        "renewable_availability": [
            renewable.get_renewable_availability(second) for second in range(config["horizon"])
        ],
    }
