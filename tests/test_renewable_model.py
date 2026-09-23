from simulation.renewable_model import RenewableEnergyModel


def test_renewable_model():

    model = RenewableEnergyModel()

    times = [0, 15, 30, 45, 60]

    print("\nRenewable Energy Availability:")

    for time in times:
        availability = model.get_renewable_availability(time)

        print(
            f"Time: {time:>2} sec | "
            f"Availability: {availability:.2f}"
        )

        # Availability must always be between 0 and 1
        assert 0.0 <= availability <= 1.0

    # Deterministic behavior
    value1 = model.get_renewable_availability(30)
    value2 = model.get_renewable_availability(30)

    assert value1 == value2

    print("\nRenewable energy model test passed.")


if __name__ == "__main__":
    test_renewable_model()