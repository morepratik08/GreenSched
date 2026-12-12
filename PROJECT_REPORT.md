# GreenSched research report

This report describes the archived Phase 5C experiment, which used five servers, fixed runtime, and one dispatch per simulated second. The current application also runs a capacity-filling dispatcher and a synthetic hardware model. Those experiments have separate settings and results. [Project guide](README.md) · [Archived study manifest](demo/confirmation/study.json)

## Research question

Can a data center scheduler move flexible batch work into periods of higher renewable availability while preserving job completions and meeting deadlines? GreenSched compares a rule that waits for renewable power and two reinforcement learning algorithms, PPO and DQN, against immediate earliest-deadline-first scheduling.

## How the experiment works

The simulator releases jobs over time onto five servers. Each job has resource requirements, a deadline measured from arrival, and an internal amount of work. Running jobs make progress and continue after a missed deadline. The scheduler receives job requirements and deadline information, while the simulator records elapsed execution time at completion.

**Immediate EDF** starts the feasible job with the nearest deadline. **Renewable EDF** can wait when renewable availability is below 35% and the candidate job has more than 18 seconds left before its deadline. **Guarded PPO and DQN** learn when to start or wait for the EDF candidate. A guard overrides a wait for a feasible candidate with 18 seconds or less left until its deadline or at least 10 seconds already spent in the queue. Jobs can queue longer while capacity is unavailable. The augmented models also observe queue size and the oldest job's waiting time. Their training samples include more long Borg episodes.

Phase 5C compared 12 policies across 100 matched cases using 80 synthetic cases and 20 replays of one new 100-task Google Borg trace window. Each policy received the same workload, renewable profile, and evaluation horizon for a given case. Model settings and checkpoints were frozen before the comparison. The service target required at least as many job completions as immediate EDF and an on-time rate no more than two percentage points lower in each scenario, after pooling ten repetitions per scenario.

Grid electricity per completed job divides the total grid energy measured over the evaluation horizon by jobs completed in that horizon. A decrease can reflect a larger renewable contribution even if the total electricity used by the servers stays similar. [Experiment setup and reproduction commands](PROJECT_POA.md)

## Results

Renewable EDF used **2.58% less grid electricity per completed synthetic job** overall. Under high load with tight deadlines and varying renewable availability, it used **1.75% less** while the on-time completion rate fell from **85.56% to 78.06%**, outside the service target.

Guarded PPO and augmented DQN each met the target in two of three training seeds, and augmented PPO met it in one. Guarded PPO seed 44 had the largest synthetic grid electricity reduction among the passing checkpoints at **1.01%**. The best passing DQN checkpoint reduced it by **0.56%**. The passing checkpoints had essentially unchanged or slightly higher grid electricity use on the Borg replays.

| Model | Training seed | Met service target | Worst on-time gap vs EDF | Synthetic grid Wh/job change | Borg grid Wh/job change |
| --- | ---: | --- | ---: | ---: | ---: |
| Guarded PPO | 42 | Yes | 0.00 pp | −0.10% | +0.05% |
| Guarded PPO | 43 | No | −5.28 pp | +0.14% | +0.00% |
| Guarded PPO | 44 | Yes | −0.28 pp | −1.01% | +0.00% |
| Augmented PPO | 42 | Yes | 0.00 pp | +0.00% | +0.00% |
| Augmented PPO | 43 | No | −8.61 pp | +0.36% | +0.22% |
| Augmented PPO | 44 | No | −8.33 pp | +0.06% | +0.27% |
| Augmented DQN | 42 | Yes | −0.56 pp | −0.56% | +0.11% |
| Augmented DQN | 43 | No | −7.50 pp | −0.43% | +0.25% |
| Augmented DQN | 44 | Yes | −0.28 pp | −0.52% | +0.05% |

The worst gap is the lowest scenario-level difference in on-time completion compared with EDF. Energy changes pool all runs within each workload type. EDF remained the most dependable reference in this benchmark. DQN matched guarded PPO on the number of passing training seeds, with a larger worst-case service drop and a smaller best passing synthetic energy reduction. [Confirmation report](demo/confirmation/report.md) · [Per-seed service results](demo/confirmation/service_screen.csv) · [Scenario metrics](demo/confirmation/summary.csv)

## Live demonstration

Start the API and frontend as described in the project guide. Open **Comparison**, select a saved scenario and model training seed, and click **Run comparison**. The saved scenarios reproduce single-dispatch timing. The custom workload form can run the archived models with five servers, fixed runtime, and single dispatch. The Phase 5C table reports all nine archived training runs. [Project guide](README.md) · [Dashboard comparison](http://localhost:5173/#comparison)

| Replay | Seed | On-time jobs, immediate / renewable EDF | Grid Wh per completed job, immediate / renewable EDF |
| --- | ---: | ---: | ---: |
| Low load, tight deadlines | 100 | 31 / 31 | 0.6864 / 0.6527 |
| High load, tight deadlines | 200 | 32 / 25 | 0.5811 / 0.5706 |

Both EDF policies completed all 36 jobs in both replays. Start with low load and show a job that waited and still finished on time. Switch to high load and show job 21. Immediate EDF started it at 16 s with 55% renewable availability and finished at 29 s. Renewable EDF started it at 23 s with 87% availability and finished at 36 s, past its 34.75 s deadline. Use the confirmation results above for the conclusions across repeated runs.

## Limits of the evidence

The benchmark models five servers, one dispatch decision per simulated second, and non-preemptive execution. The Borg replays preserve recorded workload timing and resource requests from a filtered trace window, while GreenSched supplies the job deadlines and renewable profile. Twenty replays vary those simulated inputs within one observed workload window. The experiments measure simulated grid electricity and deadline performance. They provide a basis for evaluating a scheduler advisory policy in a real testbed with observed power and deadline data.
