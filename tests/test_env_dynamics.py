from rl.datacenter_env import GreenSchedEnv


def main():
    print("=== GreenSchedEnv Dynamics Diagnostic ===")

    env = GreenSchedEnv(
        num_servers=5,
        cpu_capacity=100,
        memory_capacity=16,
        jobs_per_episode=20,
        seed=42,
    )

    observation, info = env.reset(seed=42)

    print("\nInitial state:")
    print("Simulation time:", env.current_time)
    print("Running jobs:", env.data_center.running_jobs)

    print("\n--- Scheduling jobs ---")

    for step in range(10):
        # Always choose a different server when possible.
        action = step % env.num_servers

        observation, reward, terminated, truncated, info = env.step(action)

        state = env.data_center.get_state()

        print(f"\nStep {step + 1}")
        print("Action:", action)
        print("Time:", env.current_time)
        print("Reward:", reward)
        print("Running jobs:", state["running_jobs"])
        print("Completed jobs:", state["completed_jobs"])
        print("Deadline violations:", info["deadline_violations"])

        if terminated or truncated:
            break

    print("\n=== Final state ===")
    print("Simulation time:", env.current_time)
    print("Running jobs:", env.data_center.running_jobs)
    print("Completed jobs:", env.data_center.completed_jobs)

    print("\nCompletion records:")

    for record in env.data_center.get_completion_records():
        print(record)

    print("\nDiagnostic completed.")


if __name__ == "__main__":
    main()