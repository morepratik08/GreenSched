from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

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


class SimulationRequest(BaseModel):
    scheduler: str = "round_robin"
    jobs: int = Field(default=10, ge=0)
    servers: int = Field(default=4, ge=1)
    seed: int = 42
    arrival_interval: float = Field(default=1, ge=0, allow_inf_nan=False)
    horizon: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    renewable_fraction: float | None = Field(default=None, ge=0, le=1)
    deadline_offset: float = Field(default=0, ge=-7, allow_inf_nan=False)
    renewable_threshold: float = Field(default=0.5, ge=0, le=1)
    urgency_margin: float = Field(default=14, ge=0, allow_inf_nan=False)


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

    # Create servers
    servers = [
        Server(
            server_id=i + 1,
            cpu_capacity=100,
            memory_capacity=16
        )
        for i in range(request.servers)
    ]

    # Create DataCenter
    data_center = DataCenter(servers)

    # Generate workload
    jobs = generate_jobs(
        num_jobs=request.jobs,
        seed=request.seed,
        start_job_id=0,
        arrival_interval=request.arrival_interval,
        deadline_offset=request.deadline_offset,
    )

    # Select scheduler
    if request.scheduler == "round_robin":
        scheduler = RoundRobinScheduler()

    elif request.scheduler == "greedy":
        scheduler = GreedyLeastLoadedScheduler()

    elif request.scheduler == "edf":
        scheduler = EarliestDeadlineFirstScheduler()

    elif request.scheduler == "renewable_edf":
        scheduler = EarliestDeadlineFirstScheduler(
            renewable_threshold=request.renewable_threshold, urgency_margin=request.urgency_margin,
        )

    else:
        return {
            "error": "Invalid scheduler. Use 'round_robin', 'greedy', 'edf', or 'renewable_edf'."
        }

    # Create energy and renewable models
    renewable_model = RenewableEnergyModel(constant_availability=request.renewable_fraction)
    energy_model = EnergyModel()

    # Create simulation
    simulation = Simulation(
        data_center=data_center,
        scheduler=scheduler,
        jobs=jobs,
        renewable_model=renewable_model,
        energy_model=energy_model,
        horizon=request.horizon,
    )

    # Run simulation
    results = simulation.run()

    # Add request information to response
    results["scheduler"] = request.scheduler
    results["seed"] = request.seed
    results["servers"] = request.servers

    return results
