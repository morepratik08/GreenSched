from collections import deque
from hmac import compare_digest
from logging import getLogger
from math import ceil
from os import getenv
from threading import BoundedSemaphore, Lock
from time import monotonic
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from api.benchmark import checkpoint_bytes, confirmation_results, load_checkpoint
from environment.datacenter import DataCenter
from environment.runtime_model import HardwareProfile, RuntimeModel
from environment.server import Server
from evaluation.model_improvement import FAMILIES
from evaluation.ppo_evaluation import HEURISTIC_NAMES, TestCase, evaluate_timing
from evaluation.synthetic_heuristics import SERVER_COUNT
from evaluation.wait_guard_validation import GUARD
from schedulers.edf import EarliestDeadlineFirstScheduler
from schedulers.greedy import GreedyLeastLoadedScheduler
from schedulers.round_robin import RoundRobinScheduler
from simulation.energy_model import EnergyModel
from simulation.job_generator import generate_jobs
from simulation.renewable_model import RenewableEnergyModel
from simulation.simulator import Simulation


MAX_JOBS = 250
MAX_SERVERS = 32
MAX_HORIZON = 1_800
MAX_WORK = 2_500_000
MAX_BODY_BYTES = 48_000
MAX_RUN_SECONDS = 30
MAX_RUNS_PER_MINUTE = 45
RUN_SLOTS = BoundedSemaphore(2)
REQUESTS = deque()
REQUESTS_LOCK = Lock()
LOGGER = getLogger(__name__)
POLICY = Literal["round_robin", "greedy", "edf", "renewable_edf"]
FRACTION = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]


class LimitRequestBody:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            await self.app(scope, receive, send)
            return
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body.extend(message.get("body", b""))
            if len(body) > MAX_BODY_BYTES:
                await JSONResponse({"detail": "Request body exceeds the simulation limit"}, status_code=413)(
                    scope, receive, send,
                )
                return
            if not message.get("more_body"):
                break

        async def replay():
            nonlocal body
            if body is None:
                return await receive()
            message = {"type": "http.request", "body": bytes(body), "more_body": False}
            body = None
            return message

        await self.app(scope, replay, send)


app = FastAPI(title="GreenSched API", description="Backend API for GreenSched simulation", version="2.0")
app.add_middleware(LimitRequestBody)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in getenv(
        "GREENSCHED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",") if origin.strip()],
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.exception_handler(RequestValidationError)
async def validation_error(_request, error):
    detail = [{key: item[key] for key in ("loc", "msg", "type")} for item in error.errors()]
    return JSONResponse({"detail": detail}, status_code=422)


def require_access(request: Request):
    token = getenv("GREENSCHED_API_TOKEN")
    if token:
        supplied = request.headers.get("authorization", "")
        if not compare_digest(supplied.encode(), f"Bearer {token}".encode()):
            raise HTTPException(401, "Valid API credentials are required", headers={"WWW-Authenticate": "Bearer"})
    elif request.client is None or request.client.host not in {"127.0.0.1", "::1"}:
        raise HTTPException(403, "Configure GREENSCHED_API_TOKEN for remote requests")


def run_budget(_: Annotated[None, Depends(require_access)]):
    if not RUN_SLOTS.acquire(blocking=False):
        raise HTTPException(429, "Simulation capacity is busy", headers={"Retry-After": "3"})
    try:
        now = monotonic()
        with REQUESTS_LOCK:
            while REQUESTS and REQUESTS[0] <= now - 60:
                REQUESTS.popleft()
            if len(REQUESTS) >= MAX_RUNS_PER_MINUTE:
                retry_after = max(1, ceil(60 - (now - REQUESTS[0])))
                raise HTTPException(429, "Simulation request limit reached", headers={"Retry-After": str(retry_after)})
            REQUESTS.append(now)

        def check():
            if monotonic() - now > MAX_RUN_SECONDS:
                raise HTTPException(503, "Simulation time budget exceeded. Reduce jobs, servers, or horizon.")

        yield check
    finally:
        RUN_SLOTS.release()


class HardwareConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cores: int = Field(default=4, ge=1, le=128)
    clock_ghz: float = Field(default=3, ge=0.1, le=10, allow_inf_nan=False)
    operations_per_cycle: float = Field(default=2, ge=0.1, le=128, allow_inf_nan=False)
    cache_bandwidth_gb_s: float = Field(default=120, ge=0.1, le=10_000, allow_inf_nan=False)
    memory_bandwidth_gb_s: float = Field(default=24, ge=0.1, le=10_000, allow_inf_nan=False)


class WorkloadConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    jobs: int = Field(default=10, ge=0, le=MAX_JOBS)
    servers: int = Field(default=4, ge=1, le=MAX_SERVERS)
    seed: int = Field(default=42, ge=-(2**32), le=2**32 - 1)
    arrival_interval: float = Field(default=1, ge=0, le=MAX_HORIZON, allow_inf_nan=False)
    horizon: float | None = Field(default=None, gt=0, le=MAX_HORIZON, allow_inf_nan=False)
    renewable_fraction: FRACTION | None = None
    renewable_phase: float = Field(default=0, ge=0, lt=60, allow_inf_nan=False)
    renewable_profile: list[FRACTION] | None = Field(default=None, min_length=1, max_length=MAX_HORIZON)
    renewable_capacity_kw: float | None = Field(default=None, ge=0, le=1_000, allow_inf_nan=False)
    idle_power_kw: float = Field(default=0.1, ge=0, le=10, allow_inf_nan=False)
    max_power_kw: float = Field(default=0.5, ge=0, le=10, allow_inf_nan=False)
    facility_multiplier: float = Field(default=1, ge=1, le=10, allow_inf_nan=False)
    deadline_offset: float = Field(default=0, ge=-7, le=MAX_HORIZON - 35, allow_inf_nan=False)
    renewable_threshold: FRACTION = 0.5
    urgency_margin: float = Field(default=14, ge=0, le=MAX_HORIZON, allow_inf_nan=False)
    hardware_runtime: bool = False
    hardware: HardwareConfig = Field(default_factory=HardwareConfig)
    ema_alpha: float = Field(default=0.3, gt=0, le=1, allow_inf_nan=False)
    dispatch_mode: Literal["parallel", "single"] = "parallel"

    @model_validator(mode="after")
    def validate_work(self):
        if self.renewable_fraction is not None and self.renewable_profile is not None:
            raise ValueError("Choose a renewable fraction or a renewable time series")
        if self.idle_power_kw > self.max_power_kw:
            raise ValueError("Idle power must be no greater than maximum power")
        if self.renewable_profile is not None and (
            self.horizon is None or len(self.renewable_profile) < ceil(self.horizon)
        ):
            raise ValueError("A renewable time series needs a horizon and one sample per simulated second")
        estimated_horizon = self.horizon if self.horizon is not None else (
            max(0, self.jobs - 1) * self.arrival_interval + 35 + self.deadline_offset + self.jobs
        )
        if estimated_horizon > MAX_HORIZON or self.jobs * self.servers * ceil(estimated_horizon) > MAX_WORK:
            raise ValueError("Workload exceeds the simulation budget. Reduce jobs, servers, or horizon.")
        return self

    def renewable_model(self):
        return RenewableEnergyModel(self.renewable_fraction, phase=self.renewable_phase,
                                    profile=self.renewable_profile, capacity_kw=self.renewable_capacity_kw)

    def energy_model(self):
        return EnergyModel(idle_power_kw=self.idle_power_kw, max_power_kw=self.max_power_kw,
                           facility_multiplier=self.facility_multiplier)

    def runtime_model(self):
        if self.hardware_runtime:
            return RuntimeModel(HardwareProfile(**self.hardware.model_dump()), alpha=self.ema_alpha)
        return None


class SimulationRequest(WorkloadConfig):
    scheduler: POLICY = "round_robin"


class ComparisonRequest(WorkloadConfig):
    jobs: int = Field(default=10, ge=1, le=MAX_JOBS)
    servers: int = Field(default=SERVER_COUNT, ge=1, le=MAX_SERVERS)
    renewable_threshold: FRACTION = 0.35
    urgency_margin: float = Field(default=18, ge=0, le=MAX_HORIZON, allow_inf_nan=False)
    model_seed: Literal[42, 43, 44] = 42


class RunResult(BaseModel):
    model_config = ConfigDict(extra="allow")
    requested_jobs: int
    released_jobs: int
    completed_jobs: int
    on_time_jobs: int
    unresolved_jobs: int
    simulation_time: float
    job_records: list[dict]


class ComparisonResult(BaseModel):
    config: dict
    policies: dict[str, RunResult]
    unavailable: dict[str, str]
    renewable_availability: list[float]


@app.get("/")
def root():
    return {"message": "GreenSched API is running"}


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/ready", dependencies=[Depends(require_access)])
def ready():
    try:
        snapshot = confirmation_results()
        for row in snapshot["rows"]:
            family = row["family"]
            checkpoint_bytes(f'{family}_seed_{row["seed"]}', family.split("_", 1)[0])
    except (OSError, ValueError, KeyError) as error:
        raise HTTPException(503, "Packaged demonstration artifacts failed verification") from error
    return {"status": "ready", "study": snapshot["study"]}


def make_jobs(request):
    return generate_jobs(
        request.jobs, seed=request.seed, arrival_interval=request.arrival_interval,
        deadline_offset=request.deadline_offset, hardware_runtime=request.hardware_runtime,
    )


def simulate_heuristic(request, policy, jobs, *, check_budget=None):
    servers = [Server(server_id=i + 1) for i in range(request.servers)]
    schedulers = {
        "round_robin": RoundRobinScheduler(), "greedy": GreedyLeastLoadedScheduler(),
        "edf": EarliestDeadlineFirstScheduler(),
        "renewable_edf": EarliestDeadlineFirstScheduler(
            renewable_threshold=request.renewable_threshold, urgency_margin=request.urgency_margin,
        ),
    }
    simulation = Simulation(
        DataCenter(servers, runtime_model=request.runtime_model()), schedulers[policy], jobs,
        request.renewable_model(), request.energy_model(), horizon=request.horizon,
        parallel_dispatch=request.dispatch_mode == "parallel",
    )
    return simulation.run(check_budget=check_budget) | {
        "scheduler": policy, "seed": request.seed, "servers": request.servers,
        "dispatch_mode": request.dispatch_mode, "hardware_runtime": request.hardware_runtime,
    }


@app.post("/simulate", response_model=RunResult)
def run_simulation(request: SimulationRequest, check_budget=Depends(run_budget)):
    result = simulate_heuristic(request, request.scheduler, make_jobs(request), check_budget=check_budget)
    renewable = request.renewable_model()
    return result | {
        "renewable_availability": [renewable.get_renewable_availability(t)
                                   for t in range(ceil(result["simulation_time"]))],
        "config": request.model_dump() | {"horizon": result["horizon"]},
    }


def compare_workload(request, *, check_budget=None):
    jobs = tuple(make_jobs(request))
    policies = {policy: simulate_heuristic(request, policy, jobs, check_budget=check_budget)
                for policy in HEURISTIC_NAMES}
    horizon = policies["edf"]["simulation_time"]
    renewable = request.renewable_model()
    unavailable = {}
    if (request.servers != SERVER_COUNT or request.hardware_runtime or request.dispatch_mode != "single"
            or request.renewable_capacity_kw is not None
            or (request.idle_power_kw, request.max_power_kw, request.facility_multiplier) != (0.1, 0.5, 1)):
        reason = f"Archived checkpoints require {SERVER_COUNT} servers, fixed runtime, single dispatch, and default power"
        unavailable = {family: reason for family, _, _ in FAMILIES}
    else:
        case = TestCase(
            "synthetic", "dashboard", "flat" if request.renewable_fraction is not None else "varying",
            request.seed, jobs, horizon, request.renewable_fraction, request.renewable_phase,
            tuple(request.renewable_profile) if request.renewable_profile else None,
        )
        for family, algorithm, variant in FAMILIES:
            try:
                model = load_checkpoint(f"{family}_seed_{request.model_seed}", algorithm)
                policies[family] = evaluate_timing(
                    case, model, dispatch_guard=GUARD, queue_features=variant == "guarded_augmented",
                    check_budget=check_budget,
                )
            except HTTPException:
                raise
            except Exception:
                LOGGER.exception("Could not load or run archived policy %s", family)
                unavailable[family] = "Archived checkpoint could not be loaded or evaluated"
    return {
        "config": request.model_dump() | {"horizon": horizon}, "policies": policies, "unavailable": unavailable,
        "renewable_availability": [renewable.get_renewable_availability(t) for t in range(ceil(horizon))],
    }


@app.post("/compare", response_model=ComparisonResult)
def compare(request: ComparisonRequest, check_budget=Depends(run_budget)):
    return compare_workload(request, check_budget=check_budget)


@app.get("/benchmark/confirmation", dependencies=[Depends(require_access)])
def benchmark_confirmation():
    try:
        return confirmation_results()
    except FileNotFoundError as error:
        raise HTTPException(404, "The archived Phase 5C snapshot is missing") from error
    except (OSError, ValueError, KeyError) as error:
        raise HTTPException(503, "The archived Phase 5C snapshot is invalid") from error


REPLAY_CONFIGS = {
    "low_load": {"seed": 100, "arrival_interval": 4},
    "high_load": {"seed": 200, "arrival_interval": 0.75},
}


@app.get("/replays/{scenario}", response_model=ComparisonResult)
def run_saved_replay(scenario: Literal["low_load", "high_load"], model_seed: int = Query(42, ge=42, le=44),
                     check_budget=Depends(run_budget)):
    return compare_workload(ComparisonRequest(
        jobs=36, horizon=240, dispatch_mode="single", model_seed=model_seed, **REPLAY_CONFIGS[scenario],
    ), check_budget=check_budget)
