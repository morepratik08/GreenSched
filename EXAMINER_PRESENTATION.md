# GreenSched examiner presentation

**Lead with the research question.** Can we run flexible data center jobs when more renewable power is available while still finishing them on time?

**Lead with the answer.** In our simulation, renewable-aware scheduling reduced grid electricity use. The savings came with a deadline trade-off, especially when many jobs arrived close together.

## Main findings

| Finding | What it means |
| --- | --- |
| **Renewable EDF used 2.58% less grid electricity per completed synthetic job.** | Both policies completed all **2,880 jobs** and used **3.6461 kWh** of total electricity. Renewable EDF shifted some of that electricity demand from the grid to renewables. |
| **The renewable profile mattered.** | Grid electricity savings were **5.24%** when renewable availability varied and **0%** when it stayed flat. Waiting only helped when the electricity mix changed. |
| **Waiting became costly under heavy load.** | With tight deadlines and varying renewable supply, on-time completion dropped from **85.56% to 78.06%** under Renewable EDF. The scheduler still completed the jobs, but more finished late. |
| **The learned models were sensitive to training.** | Guarded PPO and Augmented DQN met the service target in **2 of 3 training seeds** each. Augmented PPO passed in **1 of 3**. The best passing PPO saved **1.01%** on synthetic cases, and the best passing DQN saved **0.56%**. Grid electricity use was essentially unchanged or slightly higher for the passing models on the Borg replays. |

The **service target** required a policy to complete at least as many jobs as Immediate EDF and keep its on-time completion rate within **two percentage points** of EDF in each scenario. The confirmation benchmark covered **100 matched cases** and **1,200 policy runs**. [Research report](PROJECT_REPORT.md)

## What we built

- **A data center simulator** that tracks job arrivals, queueing, CPU and memory capacity, execution progress, deadlines, and electricity use. The scheduler makes decisions without knowing the job’s exact execution time in advance.
- **Seven scheduler options on one dashboard.** Round Robin, Greedy Least Loaded, Immediate EDF, Renewable EDF, Guarded PPO, Augmented PPO, and Augmented DQN can run on the same workload for a fair comparison.
- **An energy-aware start decision.** EDF picks the feasible job with the nearest deadline. Renewable EDF applies a rule to decide whether to start it now or leave it queued. PPO and DQN learn that start-or-wait decision, with a guard limiting how long they can defer a job.
- **A reproducible benchmark and job timeline.** The dashboard shows arrival, start, deadline, and finish alongside renewable availability. It also shows results for all nine trained checkpoints. Testing used synthetic workloads and replays of a Google Borg trace window. The deadlines and renewable profiles in the Borg replays were simulated. [Comparison dashboard](http://localhost:5173/#comparison)

## Where it could be used

- **Flexible batch workloads** such as routine analytics, report generation, or offline data processing. These jobs can sometimes wait when their deadlines leave room.
- **Evaluating scheduling rules before deployment.** An operator can replay the same workload under different policies and check how much grid electricity changes, how many jobs finish, and how many meet their deadlines.
- **A future advisory layer for an existing scheduler.** GreenSched could recommend when to release eligible batch jobs, while the cluster scheduler handles placement and resource constraints. The current deliverable is a simulation prototype with a working dashboard.

## What to show in the demo

1. **Run the low-load replay and select Job 0.** Immediate EDF runs it from **0 to 9 s**. Renewable EDF runs it from **13 to 22 s**, when more renewable power is available. Both meet the **31 s** deadline. This shows where waiting helps.
2. **Switch to the high-load replay and select Job 21.** Immediate EDF finishes it at **29 s**. Renewable EDF finishes it at **36 s**, past the **34.75 s** deadline. This shows what waiting can cost.
3. **Open the benchmark table.** The timeline illustrates one decision. The repeated runs and training seeds support the overall findings.

## Suggested closing

> GreenSched shows when flexible job scheduling can reduce grid electricity and how much deadline performance we give up to do it. Immediate EDF was our most dependable reference. The renewable rule showed savings when the workload had room to wait, and the learned policies showed why we need to test across workloads and training seeds before relying on them.
