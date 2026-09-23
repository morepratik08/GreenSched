from rl.datacenter_env import GreenSchedEnv


def main():
    print("Creating GreenSchedEnv...")

    env = GreenSchedEnv(
        num_servers=5,
        cpu_capacity=100,
        memory_capacity=16,
        jobs_per_episode=10,
        seed=42,
    )

    observation, info = env.reset(seed=42)

    print("\nInitial observation:")
    print(observation)

    print("\nObservation shape:")
    print(observation.shape)

    print("\nExpected shape:")
    print(env.observation_space.shape)

    assert observation.shape == (16,)
    assert observation.shape == env.observation_space.shape

    print("\nInitial simulation time:")
    print(env.current_time)

    # Take a few scheduling actions.
    for step_number in range(5):
        action = step_number % env.num_servers

        observation, reward, terminated, truncated, info = env.step(action)

        print(f"\nStep {step_number + 1}")
        print(f"Action: {action}")
        print(f"Simulation time: {env.current_time}")
        print(f"Reward: {reward}")
        print(f"Info: {info}")
        print(f"Observation shape: {observation.shape}")

        assert observation.shape == (16,)

        if terminated or truncated:
            break

    print("\nBasic GreenSchedEnv test passed.")


if __name__ == "__main__":
    main()