from environment.server import Server
from environment.job import Job
from simulation.energy_model import EnergyModel


def test_energy_model():

    # Create servers
    server1 = Server(
        server_id=1,
        cpu_capacity=100,
        memory_capacity=16
    )

    server2 = Server(
        server_id=2,
        cpu_capacity=100,
        memory_capacity=16
    )

    # Create and assign a job to server 1
    job = Job(
        job_id=1,
        cpu_required=50,
        memory_required=8,
        execution_time=10,
        deadline=20,
        job_type="CPU"
    )

    assert server1.assign_job(job) is True

    # Create Energy Model
    energy_model = EnergyModel()

    # Calculate energy for 60 seconds
    server_energy = energy_model.calculate_server_energy(
        server1,
        60
    )

    total_energy = energy_model.calculate_total_energy(
        [server1, server2],
        60
    )

    print("\nEnergy Model Test")
    print("-----------------")
    print(f"Server 1 energy : {server_energy:.6f} kWh")
    print(f"Total energy    : {total_energy:.6f} kWh")

    # Basic validity checks
    assert server_energy >= 0
    assert total_energy >= server_energy

    # Deterministic result
    server_energy_again = energy_model.calculate_server_energy(
        server1,
        60
    )

    assert server_energy == server_energy_again

    print("\nEnergy model test passed.")


if __name__ == "__main__":
    test_energy_model()