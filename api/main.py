from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from environment.server import Server
from environment.datacenter import DataCenter

from simulation.job_generator import generate_jobs
from simulation.renewable_model import RenewableEnergyModel
from simulation.energy_model import EnergyModel
from simulation.simulator import Simulation

from schedulers.round_robin import RoundRobinScheduler
from schedulers.greedy import GreedyLeastLoadedScheduler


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
    jobs: int = 10
    servers: int = 4
    seed: int = 42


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
        start_job_id=0
    )

    # Select scheduler
    if request.scheduler == "round_robin":
        scheduler = RoundRobinScheduler()

    elif request.scheduler == "greedy":
        scheduler = GreedyLeastLoadedScheduler()

    else:
        return {
            "error": "Invalid scheduler. Use 'round_robin' or 'greedy'."
        }

    # Create energy and renewable models
    renewable_model = RenewableEnergyModel()
    energy_model = EnergyModel()

    # Create simulation
    simulation = Simulation(
        data_center=data_center,
        scheduler=scheduler,
        jobs=jobs,
        renewable_model=renewable_model,
        energy_model=energy_model
    )

    # Run simulation
    results = simulation.run()

    # Add request information to response
    results["scheduler"] = request.scheduler
    results["seed"] = request.seed
    results["servers"] = request.servers

    return results