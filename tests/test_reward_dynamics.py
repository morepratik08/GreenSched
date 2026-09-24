from rl.datacenter_env import GreenSchedEnv


def run_sequence(actions, seed=42):
    env = GreenSchedEnv(
        num_servers=5,
        cpu_capacity=100,
        memory_capacity=16,
        jobs_per_episode=15,
        seed=seed,
    )

    env.reset(seed=seed)

    rewards = []
    states = []

    for action in actions:
        observation, reward, terminated, truncated, info = env.step(action)

        rewards.append(reward)

        states.append({
            "time": env.current_time,
            "running_jobs": list(
                env.data_center.get_state()["running_jobs"]
            ),
            "completed_jobs": list(
                env.data_center.get_state()["completed_jobs"]
            ),
            "deadline_violations": info["deadline_violations"],
            "valid_action": info["valid_action"],
            "energy_kwh": info["energy_kwh"],
        })

        if terminated or truncated:
            break

    return rewards, states


def main():
    print("=== Reward Dynamics Diagnostic ===")

    # Two policies that differ in where the first job is placed.
    #
    # After the first decision, the remaining actions are identical.
    actions_a = [0, 0, 1, 2, 3, 4, 0, 1, 2, 3, 4, 0, 1, 2, 3]
    actions_b = [1, 0, 1, 2, 3, 4, 0, 1, 2, 3, 4, 0, 1, 2, 3]

    rewards_a, states_a = run_sequence(actions_a)
    rewards_b, states_b = run_sequence(actions_b)

    print("\nPolicy A:")
    print("Rewards:", rewards_a)

    print("\nPolicy B:")
    print("Rewards:", rewards_b)

    print("\n--- Comparing states ---")

    for i, (state_a, state_b) in enumerate(
        zip(states_a, states_b)
    ):
        print(f"\nStep {i + 1}")

        print("A:", state_a)
        print("B:", state_b)

        if state_a != state_b:
            print(">>> DIFFERENCE DETECTED")

    print("\n--- Reward differences ---")

    differences_found = False

    for i, (reward_a, reward_b) in enumerate(
        zip(rewards_a, rewards_b)
    ):
        if abs(reward_a - reward_b) > 1e-9:
            print(
                f"Step {i + 1}: "
                f"A={reward_a:.6f}, "
                f"B={reward_b:.6f}"
            )
            differences_found = True

    if differences_found:
        print("\nAgent actions affect the simulation/reward.")
    else:
        print("\nWARNING: No reward differences detected.")

    print("\nDiagnostic completed.")


if __name__ == "__main__":
    main()