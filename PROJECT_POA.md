# GreenSched plan of action

## Terms in plain language

### Jobs and scheduling

| Term | Meaning |
| --- | --- |
| Data center, cluster, and server | A data center houses computing equipment. A cluster is a group of machines managed together. A server, sometimes called a node, is one of the machines that can run jobs. |
| Batch job and workload | A batch job is a task submitted to run in the background, such as processing a set of files. A workload is the full set of jobs the system receives, including when they arrive and what they need. |
| CPU, memory, and resource request | CPU is processing capacity. Memory, or RAM, holds data while a job runs. A resource request tells the scheduler how much of each the job needs. |
| Utilization, contention, and concurrency | Utilization is how much of a server's capacity is in use. Contention is competition for shared resources. Concurrency is how many jobs are active at the same time. |
| Scheduler, queue, and placement | The scheduler decides when and where jobs run. The queue holds jobs waiting to start. Placement is the choice of server. Dispatch means starting a job on a server. |
| Admission and deferral | Admission lets a job enter the system or become eligible to run. Deferral means deliberately leaving an eligible job in the queue until a later decision. |
| Arrival, service budget, and deadline | Arrival is when the job enters the system. Its service budget is the time allowed from arrival to completion. Its absolute deadline is the clock time at which that budget expires. |
| Queue delay, runtime, and overdue job | Queue delay is the time from arrival to start. Runtime is the time from start to finish for a job that runs continuously. A job still waiting or running after its deadline is overdue. |
| Job progress, work units, and service rate | Progress is how much work a job has completed. Work units are the simulator's internal measure of that work. The service rate is how much work gets done per unit of simulated time. |
| Non-preemptive execution, checkpoint, and migration | In a non-preemptive run, a started job keeps running until it finishes. A job checkpoint saves enough execution state to resume later. Migration moves an executing job to another server and can add time and energy costs. |
| Baseline and heuristic | A baseline is a reference method used for comparison. A heuristic is a practical rule for making decisions, such as starting the waiting job with the earliest deadline. |
| Round Robin, Greedy Least Loaded, and EDF | Round Robin rotates among servers that can run a job. Greedy Least Loaded picks the feasible server with the lowest current load. Earliest Deadline First (EDF) gives the next scheduling opportunity to the feasible job due soonest. |
| Renewable threshold and urgency margin | The threshold is the renewable level at which the rule is willing to start flexible work. The urgency margin is the time left before a deadline at which the rule stops deliberately waiting. |
| Dispatch guard | A rule that can override a wait decision when the selected job is close to its deadline or has already waited too long. It applies when a server has room to start the job. |

### Simulation and machine learning

| Term | Meaning |
| --- | --- |
| Simulator, time step, and event-driven simulation | A simulator models the system in software. A time step, or tick, advances its clock by a fixed interval. An event-driven simulation advances to the next relevant event, such as a job arrival or completion. |
| Gymnasium and SimPy | Gymnasium gives the learning model a standard way to interact with the simulator. SimPy is a Python tool for building event-driven simulations. |
| Reinforcement learning, agent, and policy | Reinforcement learning trains an agent by giving it feedback on its decisions. The agent is the decision maker. Its policy is the rule it learns for choosing an action from what it can observe. |
| Observation, action, space, and reward | An observation is what the agent can see, such as the queue and server load. An action is what it can do, such as starting a job or waiting. A space describes possible observations or actions. A reward is numerical feedback used during training. |
| Episode and environment step | An episode is one run of the training scenario. A step is one interaction in that run, such as attempting to place a job and then advancing the simulator. |
| PPO, Stable-Baselines3, and DQN | Proximal Policy Optimization (PPO) is the training algorithm used here. Stable-Baselines3 is the Python library that provides it. A Deep Q-Network (DQN) is another learning method that estimates how valuable each possible action is. |
| Training checkpoint and inference | A training checkpoint is a saved copy of the model. Inference means using the trained model to make a decision. |
| CPU training, GPU, and parallel runs | CPU training uses the computer's main processor. A graphics processing unit (GPU) can speed up some kinds of model training. Parallel runs use multiple processor cores or machines to work on several experiments at once. |
| Training pilot and steps per second | A training pilot is a short run that checks whether the model learns and measures how fast it runs. Steps per second counts how many simulator interactions it processes each second of real time. |
| Synthetic workload, trace, and replay | A synthetic workload is created by code. A trace is a recorded timeline from a real system. Replay means driving a simulation with the same sequence of inputs again. |
| Borg, cluster cell, and BigQuery | Borg is Google's internal cluster manager. A Borg cell is a group of machines it manages together. Google makes its public workload traces available through BigQuery, a service that lets us select parts of a large dataset. |
| Trace-derived workload and calibration | A trace-derived workload is built from parts or patterns of a real recording. Calibration means adjusting the simulator so selected behaviors, such as arrival rates or job lengths, resemble the recorded data. |
| Seed, validation, and held-out test | A seed lets us reproduce the same generated inputs. Validation runs help tune settings. Held-out test runs are kept separate during tuning and training so they can test performance on new cases. |
| Benchmark, control, and evaluation horizon | A benchmark is a repeatable comparison under defined conditions. A control gives a reference case, such as keeping renewable availability constant. The evaluation horizon is when all measurements for a run stop. |

### Energy, results, and deployment

| Term | Meaning |
| --- | --- |
| kWh, grid electricity, and renewable share | A kilowatt-hour (kWh) measures energy. Grid electricity is the portion of energy the model assigns to the power grid after accounting for renewable supply. Renewable share is renewable energy used divided by total energy used. |
| Renewable profile and carbon intensity | A renewable profile describes how available solar or wind power changes over time. Carbon intensity is how much carbon dioxide equivalent the electricity supply emits per kWh. |
| Grid kWh per completed job and on-time completion rate | The first is grid energy divided by how many jobs finished. The second is the share of all submitted jobs that finished by their deadline. We report both because serving fewer jobs can make total energy look lower. |
| Throughput, median, and 95th percentile | Throughput is the number of jobs finished per unit of time. The median is the middle value. About 95% of measured queue delays are at or below the 95th-percentile delay. |
| Arrival patterns and burstiness | An arrival pattern describes how jobs enter over time. A burst is a period when many jobs arrive close together. |
| API, FastAPI, and React | An API is how software components exchange requests and results. FastAPI is the Python tool used to serve GreenSched results. React builds the dashboard people see in a browser. |
| Kubernetes, Pod, and plugin | Kubernetes runs and manages applications across a cluster. A Pod is the unit Kubernetes places on a node. A plugin adds behavior at a defined point in the scheduler, such as ranking eligible nodes. |
| Telemetry, quota, fallback, and shadow mode | Telemetry is measured information from the system. A quota limits how much of a resource can be used. A fallback is the backup rule. In shadow mode, the model's decisions are logged while the existing scheduler stays in control. |
| Prototype and testbed | A prototype is a working research version of the system. A testbed is a controlled setup for trying it with real software or machines. |
| Forecast error and server consolidation | Forecast error is the difference between predicted and actual conditions, such as renewable availability. Server consolidation packs jobs onto fewer servers so others may be able to sleep and save energy. |

## Objective

Determine when a data center can reduce simulated grid electricity per completed batch job by delaying flexible jobs, while maintaining on-time completion and acceptable queue delays. Compare a simple renewable-aware scheduling rule with Proximal Policy Optimization (PPO) under the same conditions. Policies schedule using information available at decision time. Actual runtime becomes an outcome measured after completion.

## Current status

- The simulator models CPU and memory limits, server energy use, and a synthetic renewable signal. Round Robin and Greedy Least Loaded run through the FastAPI endpoint and React comparison dashboard. [Simulator](simulation/simulator.py) · [API](api/main.py) · [Dashboard](frontend/src/pages/Comparison.jsx)
- Round Robin, Greedy Least Loaded, and the PPO environment now use one simulation loop. Jobs arrive over time, wait in a first-in-first-out queue, and keep progressing after a deadline miss. The simulator records each miss once, measures runtime after completion, and accounts for energy through the same configured horizon for every policy. [Shared simulator](simulation/simulator.py) · [Job progress](environment/datacenter.py)
- Earliest Deadline First (EDF) and its renewable-aware version are available through `POST /simulate`. Both can choose the earliest feasible job from the pending queue. The renewable-aware version can defer that job using time until deadline and the current renewable fraction. [EDF policies](schedulers/edf.py) · [API](api/main.py)
- The Borg workload pipeline imports real task lifecycles, writes separate training, validation, and test scenarios, and supplies seeded blocks for training. PPO training mixes synthetic scenarios with blocks of 50 tasks drawn from the Borg training split. [Borg importer](evaluation/borg_workloads.py) · [Trace workload loader](simulation/trace_workload.py) · [Training workloads](rl/training_workloads.py)
- The PPO benchmark uses five identical servers. Its EDF timing mode chooses **dispatch** or **wait**. The same EDF selector and least-loaded placement rule choose the candidate and server for both PPO and the heuristic timing comparison. PPO observes resource use, renewable availability, clock progress, and the selected job's resource requests and time left before its deadline. Job work stays internal to the simulator. [PPO environment](rl/datacenter_env.py) · [Training entry point](rl/train_ppo.py)

## Work plan

Codex will implement, test, and document the phases below. Check off a phase after its deliverable has been verified.

- [x] **Phase 0. Establish the prototype.** Built the energy and renewable models, Round Robin and Greedy Least Loaded, the dashboard connection, and the PPO training entry point. Removed actual runtime from PPO observations and verified that a short CPU training and inference run works with the updated inputs.
- [x] **Phase 1. Build one benchmark for every scheduler.** Added arrival times, a pending-job queue, an explicit wait action, progress-based completion, and deadlines measured from arrival. Verified capacity checks, resource release, overdue status, energy accounting, and identical results when the same policy is replayed through the heuristic runner and Gymnasium. The API and CPU PPO training passed smoke checks. [Benchmark tests](tests/test_simulator.py)
- [x] **Phase 2. Run the synthetic heuristic study.** Ran 320 held-out comparisons across four policies and eight scenarios using ten test seeds. Tuned the waiting rule on separate validation seeds, recorded the service trade-off, and saved a replayable demo case. [Study runner](evaluation/synthetic_heuristics.py)
- [x] **Phase 3. Build authentic workload scenarios from Google Borg.** Imported 350 real tasks from three chronological windows in ClusterData2011, with no source job collection shared across splits. Verified training-block sampling and replay of the prepared scenarios. [Borg importer](evaluation/borg_workloads.py)
- [x] **Phase 4. Retrain PPO and choose the compute environment.** Aligned PPO's selector and placement rules with the EDF timing comparison. Trained three seeds on mixed synthetic and Borg workloads on the local CPU. Saved periodic checkpoints and per-run metadata, verified that a checkpoint resumes, and checked the models on validation scenarios. [Training entry point](rl/train_ppo.py)
- [x] **Phase 5. Evaluate on held-out scenarios.** Completed 700 policy runs over 100 matched scenarios, kept all three PPO seeds, and generated per-run metrics, scenario summaries, and plots. [Held-out evaluation runner](evaluation/ppo_evaluation.py)
- [x] **Phase 5A. Stabilize waiting.** Added the optional dispatch guard and logged whether deadline urgency or queue age triggered each override. Completed 450 runs comparing three frozen PPO seeds with and without the guard, immediate EDF, renewable EDF, and the guard alone. The guard restored completions for seed 44, while that seed still fell below the on-time target in one scenario. [Guard validation runner](evaluation/wait_guard_validation.py)
- [x] **Phase 5B. Improve and compare the learning policies.** Trained nine CPU checkpoints for the guarded PPO control, augmented PPO, and augmented DQN. Evaluated all nine on the 50 Phase 5A validation cases with the same guard and reported the mean and worst seed. The guarded PPO control passed the service screen in two seeds. Each augmented family passed in one seed. [Validation comparison](evaluation/model_improvement.py)
- [x] **Phase 5C. Run a fresh confirmation benchmark.** Completed 1,200 paired policy runs at frozen settings on fresh synthetic seeds and a separate Borg window. Guarded PPO and augmented DQN each met the service target in two of three seeds, and augmented PPO met it in one of three. [Confirmation runner](evaluation/confirmation.py)
- [x] **Phase 6. Prepare the professor demo and report.** Connected two saved EDF scenarios to the dashboard, verified the live outputs against the saved benchmark, and captured backup screenshots. Documented the experiment, all confirmation seeds, and limitations. [Research report](PROJECT_REPORT.md)
- [ ] **Optional phase 7. Pilot an advisory integration.** If the benchmark justifies a testbed, log PPO recommendations in shadow mode before allowing any influence on real scheduling. **Deliverable:** a testbed evaluation of placement or queue recommendations.

## Job progress and deadline handling

1. Give each simulated job an internal amount of work. At each simulation tick, advance running jobs at a defined service rate and account for their resource use and energy. Start with a fixed service rate as a control. Test variable rates separately using explicit assumptions about job classes or contention. A fixed rate and fixed work amount imply a duration, so the variable-rate scenarios test whether richer execution dynamics matter.
2. Complete each job when its work is exhausted, release its resources, and record the elapsed time from start to finish. The scheduler can use job requirements, deadline, time in queue, and status. Expose progress percentages only in experiments where the workload supplies equivalent telemetry. Keep internal work and exact remaining work out of policy inputs.
3. At the deadline, mark any job still queued or running as overdue and count the miss once. Keep tracking queued and running jobs until they finish or reach the common evaluation horizon. The queue can reprioritize pending jobs. Running jobs continue in the initial non-preemptive benchmark. Model checkpoint, restart, or migration costs before testing rescheduling of running jobs.

## Simulator and training approach

Keep the Python simulation core and use Gymnasium as the interface for PPO. Gymnasium defines how the agent resets the environment, takes a step, and receives observations and rewards. Its spaces declare the formats and ranges of observations and actions. The simulation core defines arrivals, progress, energy use, and deadlines. A fixed time step keeps the first benchmark straightforward. If processing every tick becomes too costly, consider moving the core to an event-driven model with SimPy while keeping the Gymnasium interface. [Gymnasium environment API](https://gymnasium.farama.org/main/api/env/) · [SimPy documentation](https://simpy.readthedocs.io/en/stable/index.html)

The PPO training entry point is configured for 50,000 environment steps per seed. It learns from batches of simulated dispatch and wait decisions. The timing reward subtracts one point per grid Wh and five points per deadline miss, adds half a point per completed job, and subtracts five points for each job still unfinished at the horizon. Renewable use is reported alongside grid and total electricity. [Training entry point](rl/train_ppo.py) · [Reward implementation](rl/datacenter_env.py)

For reproducible API runs, send the same `jobs`, `servers`, `seed`, `arrival_interval`, and `horizon` to `POST /simulate` for each scheduler. Set `renewable_fraction` for a flat profile or omit it for the synthetic cycle. Set `arrival_interval` to zero to submit all jobs together. The horizon is the fixed measurement window, including idle energy. `makespan` records the time of the last completion. To replay exact job inputs through Gymnasium, pass the job list via `reset(options={"jobs": jobs})` and use the same horizon and renewable model. [API request](api/main.py) · [PPO environment](rl/datacenter_env.py)

### Compute plan for a PC without a GPU

1. **Develop and benchmark locally on CPU.** Run simulator tests, heuristic experiments, and a short PPO training pilot. Record steps per second and use it to estimate how long the full runs across multiple seeds will take. Stable-Baselines3 recommends CPU execution for PPO with a small policy network like GreenSched's `MlpPolicy`. [Stable-Baselines3 PPO guidance](https://stable-baselines3.readthedocs.io/en/master/modules/ppo.html)
2. **Move longer runs if the pilot warrants it.** If simulating jobs is the slow part, test parallel simulator runs and prefer a university lab machine or another machine with more CPU cores. Google Colab is a hosted fallback for checkpointed runs. Start with its CPU runtime and compare GPU performance only if model updates take a large share of the runtime. Colab resource availability and session limits vary. [Google Colab resource limits](https://research.google.com/colaboratory/faq.html#resource-limits)
3. **Make runs portable and resumable.** Save the code version, dependencies, scenario files, seeds, model checkpoints, and metrics. Export them to persistent storage during remote runs so an interrupted session can resume from a checkpoint. Use the same evaluation command on local and remote machines.

Run `python -m rl.train_ppo --device cpu --seed 42 --timesteps 50000 --output results/ppo/new_seed_42` to train a new checkpoint. Add `--resume path/to/checkpoint.zip` and a fresh `--output` directory to continue from saved weights and optimizer state. A resumed run starts a fresh episode and treats `--timesteps` as the additional training budget. Run directories contain `model.zip`, periodic checkpoints, episode logs, and `run.json` with timing and provenance. [Training entry point](rl/train_ppo.py)

The CPU pilot took 4.3 seconds for 4,096 steps. The full runs for seeds 42, 43, and 44 each completed 50,176 steps and took 72.5, 72.7, and 59.8 seconds, respectively. The timestep total falls on a complete 512-step training batch. Final models are in `results/ppo/edf_timing_seed_<seed>/model.zip`, and the validation and timing summary is in `results/ppo/phase4_summary.json`.

In the validation check, seeds 42 and 43 dispatched immediately in both synthetic cases and the Borg validation case. Seed 44 waited through the Borg validation horizon and completed none of its 51 jobs. Keep all three checkpoints for the held-out comparison and report how sensitive the results are to the training seed.

## Workload validation

The first replay uses **Google Borg ClusterData2011**, an official trace from one Borg cell in May 2011. The manageable ClusterData2019 shard we inspected yielded no complete task lifecycles under the import filters, so we used four small, chronological ClusterData2011 shards. A wider ClusterData2019 extraction remains an option. [2011 release](https://github.com/google/cluster-data/blob/master/ClusterData2011_2.md) · [2019 release](https://github.com/google/cluster-data/blob/master/ClusterData2019.md)

| Split | Submission window, seconds from trace start | Retained tasks | Source job collections | Median observed schedule-to-finish time |
| --- | --- | ---: | ---: | ---: |
| Training | 1,800–2,700 | 217 | 38 | 266.3 s |
| Validation | 7,200–8,100 | 51 | 42 | 62.7 s |
| Held-out test | 14,400–15,300 | 82 | 40 | 149.3 s |

1. **Keep understandable task lifecycles.** Each submission window spans 15 minutes and allows 45 additional minutes to observe completion. Include batch-like tasks at free priorities 0–1 and low latency sensitivity with a single recorded submission, scheduling, and normal finish. Exclude retries, incomplete or synthesized lifecycles, unsupported requests, and job collections that appear in multiple splits. This selects a subset of the cluster's activity and underrepresents unfinished or interrupted tasks.
2. **Preserve workload patterns.** Replay the relative submit times and CPU and memory request pairs. Map the normalized requests to GreenSched server capacity. Scale arrival gaps and recorded execution intervals by the same factor of five to keep the benchmark small. Use the execution interval as internal work at the reference service rate. Generate service budgets independently between 60 and 180 simulated seconds. GreenSched supplies these budgets as experiment assumptions.
3. **Use the training split for sampling and reserve the test split.** The training sampler draws seeded, contiguous blocks so batches of related jobs and their arrival gaps stay together. The example 50-task block had a median CPU request of 1.25 simulator units, compared with 46 from the original synthetic generator. Use the separate validation window for tuning and reserve the test window for final evaluation. Each scheduler receives the same workload, deadline configuration, and renewable profile at replay.

Run `python -m evaluation.borg_workloads` to download and verify the source shards, rebuild `train.json`, `validation.json`, and `test.json`, and generate `workload_summary.json` under `results/borg_workloads/`. The summary includes source hashes, filtering counts, workload statistics, and an EDF smoke replay for each split. Use `TraceWorkload.load(...)` to prepare the job list for `GreenSchedEnv.reset(options={"jobs": jobs})`, or pass the same list and horizon to the heuristic simulator. [Importer](evaluation/borg_workloads.py) · [Replay loader](simulation/trace_workload.py)

## Renewable-energy model and experiments

- **Start with the existing synthetic model.** It uses a 60-second cycle that starts at 0% renewable availability and peaks at 100% after 30 seconds. Each simulation interval splits modeled server electricity into renewable and grid portions using that interval's fraction. The benchmark also supports a flat profile as a control for the same workloads. [Renewable model](simulation/renewable_model.py) · [Energy accounting](simulation/simulator.py)
- **Test whether waiting helps.** When renewable availability is low, the heuristic can leave a flexible job in the queue. Once the renewable threshold is met or the deadline is within the urgency margin, it starts the job if resources allow. Report grid kWh per completed job, total kWh, and service outcomes together. Waiting may draw idle power for longer, and a higher renewable share can coincide with the same or higher total electricity use.
- **Add a measured supply scenario after the synthetic comparison.** Replay recorded solar or wind output on a compatible timescale. For a site with its own renewable generation, cap renewable use at the energy actually available in each interval and assign the remaining server demand to the grid. If testing a grid-wide carbon signal instead, measure estimated emissions separately from grid kWh. The Borg workload trace and the energy profile come from separate sources. [Open Power System Data](https://data.open-power-system-data.org/time_series/) · [Google's carbon-aware computing study](https://arxiv.org/abs/2106.11750)

## First experiment

The study used 36 jobs on five servers over a fixed 240-second window. It paired runs on the same job and renewable profiles. Low load submitted one job every four seconds. High load submitted one every 0.75 seconds. Tight deadlines allowed 7–35 seconds from arrival. Relaxed deadlines added 20 seconds to the same service budgets. Renewable supply was either flat at 50% or followed the synthetic 60-second cycle.

- **Primary metrics.** Report grid kWh per completed job and the fraction of all offered jobs completed by their deadline. Always report completed-job counts alongside the energy metric.
- **Supporting metrics.** Track total server kWh, renewable share, median and 95th-percentile queue delay, throughput, and counts of late, unfinished, and rejected jobs.

The study screened 16 combinations of renewable threshold and urgency margin on five validation seeds. A rule had to avoid reducing completion counts and stay within two percentage points of EDF's on-time rate in each validation scenario. No active waiting rule met both requirements. The closest candidate waited below 35% renewable availability when more than 18 seconds remained before the deadline. Its worst validation on-time loss was 2.22 percentage points. The held-out comparison below treats this as an exploratory rule.

| Varying renewable supply | EDF grid Wh per completed job | Renewable EDF grid Wh per completed job | EDF on time | Renewable EDF on time |
| --- | ---: | ---: | ---: | ---: |
| Low load, tight deadlines | 0.639 | 0.618 | 91.1% | 91.1% |
| Low load, relaxed deadlines | 0.639 | 0.566 | 100.0% | 100.0% |
| High load, tight deadlines | 0.581 | 0.569 | 81.1% | 73.6% |
| High load, relaxed deadlines | 0.581 | 0.569 | 100.0% | 99.7% |

Both EDF variants completed all 36 jobs in every held-out run. They made the same decisions in the flat 50% control. With changing supply, the strongest gain at comparable service was about 11.4% less grid electricity per completed job under light load and relaxed deadlines. The high-load case with tight deadlines lost 7.5 percentage points of on-time completion for roughly 2% less grid electricity per completed job.

Run `python -m evaluation.synthetic_heuristics` to reproduce the study on CPU. It writes the configuration, validation trials, per-run metrics, scenario summaries, and demo case to `results/synthetic_heuristics/`. To replay the demo through the API, send the `request` object from `demo_case.json` with `scheduler` set to `edf` and again with `scheduler` set to `renewable_edf`. [Study runner](evaluation/synthetic_heuristics.py)

## Held-out PPO comparison

The final benchmark matched four heuristic policies and three frozen PPO checkpoints across 80 synthetic cases and 20 Borg replays. The Borg replays used one observed 82-task test window, with ten independently seeded deadline assignments and two synthetic renewable profiles. This measures sensitivity within that workload window.

- **PPO seeds 42 and 43.** Both matched immediate EDF on the synthetic benchmark. On Borg, both completed every task and matched EDF's 99.5% on-time rate. Seed 43's pooled grid Wh per completed job differed from EDF by less than 0.002%.
- **PPO seed 44.** It completed 1,680 of 2,880 synthetic jobs and finished 42.7% of offered jobs on time. Its pooled grid Wh per completed synthetic job was 0.942, compared with 0.622 for EDF. It completed no jobs in the 20 Borg replays, leaving the per-completed-job energy metric undefined. The evaluation retains those runs in the service and energy totals.
- **Renewable EDF.** Across the synthetic cases, it used 2.4% less pooled grid electricity per completed job while on-time completion moved from 93.1% to 92.1%. In the Borg window, grid electricity per completed job fell by about 0.1% and on-time completion moved from 99.5% to 99.2%.

Under the tested settings, PPO's results depended on the training seed, and the EDF baseline was more consistent. Run `python -m evaluation.ppo_evaluation` to reproduce the comparison. It writes `runs.csv`, `summary.csv`, `report.md`, `study.json`, and the two results plots under `results/held_out_evaluation/`. [Evaluation runner](evaluation/ppo_evaluation.py)

## Model improvement before the demo

The held-out benchmark identified two priorities. Seeds 42 and 43 behaved much like immediate EDF, leaving little energy benefit. Seed 44 completed 1,680 of 2,880 synthetic jobs and none of the 1,640 job instances in the Borg replays. Meanwhile, renewable EDF cut synthetic grid electricity per completed job by 2.4% and reduced on-time completion from 93.1% to 92.1%. The improvement work will first address reliability, then test whether learning preserves service while shifting work to renewable periods.

The dispatch guard overrides a proposed wait when a feasible job has 18 seconds or less until its deadline or has already spent 10 seconds in the queue. In the first Borg validation diagnostic, it raised seed 44 from 0 to 51 completions. Seed 44 finished 39 jobs on time versus 40 for EDF, at the same grid Wh per completed job.

The full validation compared 40 synthetic cases and 10 replays of the same Borg validation window. It confirmed that the guard improved seed 44's service while leaving seeds 42 and 43 unchanged in these cases. The original held-out results remain the reference for the original policies.

| Validation workload | Seed 44 completed without guard | Seed 44 completed with guard | Guarded seed 44 on time | Immediate EDF on time |
| --- | ---: | ---: | ---: | ---: |
| Synthetic | 819 / 1,440 | 1,440 / 1,440 | 94.2% | 94.9% |
| Borg replays | 0 / 510 | 510 / 510 | 76.1% | 77.3% |

Guarded seed 44 used 1.6% less pooled grid electricity per completed job on synthetic validation, with essentially unchanged grid use per completed job in the Borg replays. In the high-load synthetic scenario with tight deadlines and varying renewable supply, its on-time rate fell 3.9 percentage points below EDF, outside the two-point service target. Use this scenario to check whether retraining or DQN improves service while retaining any energy benefit.

Run `python -m evaluation.wait_guard_validation` on CPU to regenerate the per-run metrics, scenario summaries, and service screen in `results/wait_guard_validation/`. [Dispatch guard](schedulers/dispatch_guard.py) · [Guard validation runner](evaluation/wait_guard_validation.py)

### Phase 5B experiment design

Each model family trained on CPU for 50,176 simulator steps per seed across three seeds. The guarded PPO control kept the original observation and short Borg episodes. The augmented PPO and DQN policies added queue size and the oldest queued job's waiting time. Each Borg episode had a 25% chance of using a 120-task training block and the full replay horizon. The two augmented algorithms used the same workload seed streams, dispatch guard, and reward. The control measures the combined change in observation and episode length.

Run `python -m rl.train_ppo --device cpu --algorithm ppo --variant guarded --seed 42 --timesteps 50176 --output results/model_improvement/training/ppo_guarded_seed_42` for the control. Use `--variant guarded_augmented` for augmented PPO and add `--algorithm dqn` for DQN. Set the output directory to `<algorithm>_<variant>_seed_<seed>` under `results/model_improvement/training/` for seeds 42, 43, and 44. Run `python -m evaluation.model_improvement` to compare all nine checkpoints against the Phase 5A references on the same validation cases. [Training entry point](rl/train_ppo.py) · [Validation comparison](evaluation/model_improvement.py)

### Phase 5B validation results

| Model family | Seeds meeting the service target | Worst on-time gap versus EDF | Mean synthetic grid Wh per completed job versus EDF | Mean Borg grid Wh per completed job versus EDF |
| --- | ---: | ---: | ---: | ---: |
| Guarded PPO control | 2 / 3 | −3.89 pp | −0.52% | −0.02% |
| Augmented guarded PPO | 1 / 3 | −5.56 pp | +0.09% | +0.02% |
| Augmented guarded DQN | 1 / 3 | −3.89 pp | −0.44% | +0.02% |

All nine checkpoints avoided zero-completion runs. The guarded PPO control had the strongest seed-level service results. The two augmented families each fell short on high-load cases in two seeds, and neither improved the control's validation trade-off. Keep EDF as the reliable reference. In Phase 5C, compare frozen policies on fresh scenarios and retain the full seed spread. Details are in `results/model_improvement/validation/report.md`, `family_summary.csv`, and `service_screen.csv`.

### Phase 5C confirmation checkpoint

- [x] Choose the confirmation protocol before scoring any models. Replay synthetic seeds 200–209, which are outside the training and earlier evaluation seed ranges. Use a Borg arrival window at trace seconds 18,000–18,900, immediately after the original test observation window, with follow-up through second 20,600. Exclude candidate collections shared with the earlier splits. Ten deadline assignments and both renewable profiles replay this one window.
- [x] Keep immediate EDF, renewable EDF, and guard-only as references. Confirm all three Phase 5B families with all three seeds per family using their saved checkpoints. Guard thresholds, renewable EDF settings, and the two-percentage-point service tolerance carry over from validation.
- [x] Implement and freeze the runner. Saved seed 200 with 120 matched policy runs and the study manifest. All 43 existing tests passed.
- [x] Complete all ten seeds on CPU. Verified 100 matched cases across 12 policies, independently recalculated the service screen, and saved the final report and CSVs.

From the repository root, run `python -m evaluation.confirmation --max-new-seeds 1` for one new seed, or `python -m evaluation.confirmation` to finish. The runner writes the input manifest before evaluation and saves each complete 120-run batch under `results/confirmation/checkpoints/`. The same command reuses completed batches after an interruption. The final CSVs and report are generated after all ten batches are available. Keep the local `results/` directory to preserve the Phase 5B model files and Phase 5C checkpoints. [Confirmation runner](evaluation/confirmation.py)

### Phase 5C confirmation results

| Model family | Seeds meeting the service target | Worst on-time gap versus EDF |
| --- | ---: | ---: |
| Guarded PPO control | 2 / 3 | −5.28 pp |
| Augmented guarded PPO | 1 / 3 | −8.61 pp |
| Augmented guarded DQN | 2 / 3 | −7.50 pp |

The service target requires at least as many completions as immediate EDF and an on-time rate within two percentage points of EDF in each scenario, pooling ten repetitions per scenario. Every policy completed jobs in every run. Of the checkpoints that passed, guarded PPO seed 44 had the largest synthetic grid electricity reduction at 1.01% per completed job. Passing DQN seeds saved 0.52–0.56% on synthetic cases. Grid electricity per completed job was unchanged to two decimal places or slightly higher on Borg for all passing checkpoints. The 20 Borg replays came from one 100-task window with simulated deadlines and renewable availability.

Renewable EDF reduced synthetic grid electricity per completed job by 2.58% overall. In the high-load case with tight deadlines and varying renewable availability, it reduced on-time completion from 85.56% to 78.06% and missed the service target. The benchmark supports immediate EDF as the reference and shows that the learned policies' service results depend on the training seed. See `results/confirmation/report.md` for all passing policies and `service_screen.csv` for the scenarios where policies fell short.

## Professor demo and results presentation

1. **Open the Comparison page and run the low-load replay.** The dashboard compares four heuristics and three learned policy variants with 36 jobs, five servers, and the same 240-second renewable profile. The default EDF timelines for seed 100 show a job that waits for more renewable power and still finishes on time.
2. **Switch to the high-load replay.** Seed 200 shows a job that finishes on time under immediate EDF and keeps running past its deadline under renewable EDF. Use the job timeline to point out arrival, start, deadline, and completion.
3. **Present the full benchmark.** Use the Phase 5C results and the complete PPO and DQN seed table to explain energy savings, service, and workload limits. [Research report and demo runbook](PROJECT_REPORT.md)

The replay matches the original completion records for seed 100 and the confirmation metrics for seed 200. Browser-tested backup screenshots are saved under `results/demo/`.

## End product

- A runnable GreenSched research prototype with a job queue, progress-based simulation, arrival-based deadlines, energy accounting, the reference schedulers, and an evaluated PPO checkpoint.
- A shared benchmark with scenario settings, seeds, saved per-run metrics, and instructions to reproduce the comparisons.
- A browser dashboard or demo view that shows scheduling decisions, job outcomes, and comparisons between policies.
- A project report or paper draft that explains the design, measured results, and limitations. A real cluster plugin is a possible follow-on after the simulation study.

## Potential testbed integration

Treat PPO as an advisory policy for the existing scheduler. Start in shadow mode by logging its recommendations for eligible batch jobs while the existing scheduler continues making decisions. In a later controlled pilot, the policy can recommend when to admit a job or how to rank eligible servers. The existing scheduler enforces resource constraints, quotas, and priority, with a rule-based fallback if the model is unavailable or proposes an invalid decision. Kubernetes node-scoring plugins illustrate one way to integrate placement recommendations. Job deferral needs a separate admission or queue mechanism. Prototype tests currently target a fixed five-server configuration, so integration would need an adapter for live telemetry and the testbed's cluster configuration. [Kubernetes Scheduling Framework](https://kubernetes.io/docs/concepts/scheduling-eviction/scheduling-framework/)

## Follow-on work

Once the improved policy comparison is reproducible, test how the policies handle more long-running jobs than expected. If duration estimates are added, give every policy access to the same estimates and measure the effect of prediction error. Test irregular renewable traces and forecast errors if a forecast-based policy is added. Server sleep and consolidation remain separate extensions.
