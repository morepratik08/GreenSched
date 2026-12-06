from rl.datacenter_env import GreenSchedEnv


def main():
    print("=== Deadline Diagnostic ===")

    env = GreenSchedEnv(
        num_servers=5,
        cpu_capacity=100,
        memory_capacity=16,
        jobs_per_episode=10,
        seed=42,
    )

    env.reset(seed=42)

    terminated = False
    truncated = False
    step_count = 0

    while not terminated and not truncated:
        action = step_count % env.num_servers

        _, reward, terminated, truncated, info = env.step(action)

        step_count += 1

    print("\n=== Jobs ===")

    for job in env.jobs:
        print(
            f"Job {job.job_id}: "
            f"arrival={job.arrival_time}s, "
            f"deadline={job.absolute_deadline}s"
        )

    print("\n=== Completion Records ===")

    records = env.data_center.get_completion_records()

    for record in records:
        print(
            f"Job {record['job_id']}: "
            f"server={record['server_id']}, "
            f"start={record['start_time']}, "
            f"completion={record['completion_time']}, "
            f"deadline={record['deadline']}, "
            f"violated={record['deadline_violated']}"
        )

    print("\n=== Summary ===")

    violations = [
        record
        for record in records
        if record["deadline_violated"]
    ]

    print("Total jobs:", len(env.jobs))
    print("Completed:", len(records))
    print("Deadline violations:", len(violations))
    print("Final simulation time:", env.current_time)

    if violations:
        print("\nViolating jobs:")

        for record in violations:
            print(
                f"Job {record['job_id']} "
                f"completed at {record['completion_time']} "
                f"with deadline {record['deadline']}"
            )

    print("\nDeadline diagnostic completed.")


if __name__ == "__main__":
    main()
