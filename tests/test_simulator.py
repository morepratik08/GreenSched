from environment.server import Server
from environment.datacenter import DataCenter
from simulation.job_generator import generate_jobs
from simulation.renewable_model import RenewableEnergyModel
from simulation.energy_model import EnergyModel
from simulation.simulator import Simulation

from schedulers.round_robin import RoundRobinScheduler


def test_simulation():

    # Create servers
    servers = [
        Server(
            server_id=1,
            cpu_capacity=100,
            memory_capacity=16
        ),
        Server(
            server_id=2,
            cpu_capacity=100,
            memory_capacity=16
        )
    ]

    # Create DataCenter
    data_center = DataCenter(servers)

    # Generate reproducible jobs
    jobs = generate_jobs(
        num_jobs=5,
        seed=42
    )

    # Create components
    scheduler = RoundRobinScheduler()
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

    print("\nSimulation Results")
    print("------------------")

    for key, value in results.items():
        print(f"{key}: {value}")

    # Basic checks
    assert isinstance(results, dict)

    assert results["total_jobs"] == 5

    assert results["completed_jobs"] >= 0

    assert results["total_energy_kwh"] >= 0

    assert results["renewable_energy_kwh"] >= 0

    assert results["grid_energy_kwh"] >= 0

    assert 0.0 <= results["renewable_utilization"] <= 1.0

    assert results["simulation_time"] >= 0

    print("\nSimulation test passed.")


if __name__ == "__main__":
    test_simulation()