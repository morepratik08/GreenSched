from rl.datacenter_env import GreenSchedEnv


def main():
    print("=== Full Episode Diagnostic ===")

    env = GreenSchedEnv(
        num_servers=5,
        cpu_capacity=100,
        memory_capacity=16,
        jobs_per_episode=10,
        seed=42,
    )

    observation, info = env.reset(seed=42)

    terminated = False
    truncated = False
    step_count = 0

    while not terminated and not truncated:

        action = step_count % env.num_servers

        observation, reward, terminated, truncated, info = env.step(
            action
        )

        step_count += 1

        print(
            f"Step {step_count}: "
            f"time={env.current_time}, "
            f"reward={reward:.6f}, "
            f"running={len(env.data_center.running_jobs)}, "
            f"completed={len(env.data_center.completed_jobs)}, "
            f"terminated={terminated}"
        )

    print("\n=== Final Results ===")
    print("Simulation time:", env.current_time)
    print("Jobs in workload:", len(env.jobs))
    print("Completed jobs:", len(env.data_center.completed_jobs))
    print("Running jobs:", len(env.data_center.running_jobs))
    print(
        "Completion records:",
        len(env.data_center.get_completion_records()),
    )

    deadline_violations = sum(
        1
        for record in env.data_center.get_completion_records()
        if record["deadline_violated"]
    )

    print("Deadline violations:", deadline_violations)

    assert len(env.data_center.running_jobs) == 0

    assert (
        len(env.data_center.completed_jobs)
        == len(env.jobs)
    )

    assert (
        len(env.data_center.get_completion_records())
        == len(env.jobs)
    )

    assert terminated

    print("\nFull episode diagnostic passed.")


if __name__ == "__main__":
    main()