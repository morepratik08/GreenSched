# GreenSched examiner presentation scripts

**Group TY_H_18** · Green-Energy-Aware Job Scheduling in Data Centers Using Deep Reinforcement Learning

Allow **five to six minutes per speaker** at 120 to 130 words per minute, including the demonstration cues, or **roughly 20 to 24 minutes** for the team. Read the paragraphs aloud. The italic cues identify what to show and are for rehearsal. Open the saved replays, the simulator test, and the benchmark table before presenting so each person can point to the evidence without waiting for a run. The roles follow the proposed team split. Confirm individual wording where work was shared. [Team contribution split](TEAM_CONTRIBUTIONS.md) · [Project setup](README.md)

| Order | Speaker | Show during the talk |
| --- | --- | --- |
| 1 | Pratik Dipak More | Simulation and Dashboard, then the low-load timeline for Job 0 |
| 2 | Arjun Mahadev Munde | The three-job dispatch test and an example of the energy accounting |
| 3 | Shreyas Parshuram Nalavade | The dispatch-or-wait decision and the high-load timeline for Job 21 |
| 4 | Aryan Nitin Narkhede | The Borg workload summary and the archived Phase 5C results |

## 1. Pratik Dipak More · Dashboard and API integration

### Work done · 0:00–1:00

Good morning. We are Group TY_H_18, and our project is GreenSched. We asked whether a data center could start flexible batch jobs when more renewable electricity is available and still meet their deadlines. Think of a report that needs to be ready by morning. The operator has some freedom over when it starts, and GreenSched lets us test how to use that freedom.

My contribution covered the dashboard and its connection to the Python backend. I worked on the path from configuring a workload to seeing which jobs ran, when they finished, and how much modeled electricity the run drew from the grid. I also covered the interface for comparing schedulers and opening the timeline of an individual job.

### Impact · 1:00–1:50

An aggregate like grid electricity per completed job is useful, but an examiner or operator also needs to know what happened to the work. A lower grid figure could come with more late jobs or jobs left unfinished when the run ended. The comparison puts these outcomes side by side so we can see the cost of a scheduling decision. The timeline then lets us inspect one job and check whether its delay helped or hurt.

The same connection matters on the Dashboard, Jobs, and Servers pages. They all describe the latest saved simulation. If I run four servers, I should see four servers and the jobs from that run. That makes the demonstration traceable from the inputs to the outcome.

### How it was done · 1:50–3:45

I used React for the pages and FastAPI for the interface to the simulation. In the Simulation page, the user chooses the number of jobs and servers, a workload seed, and a policy. The advanced settings cover inputs such as the arrival interval, deadline offset, horizon, and renewable profile. The backend checks those inputs before starting the run. It also enforces limits on the amount of work an interactive request can ask for, and the app shows a specific error when a configuration is invalid.

For a comparison, the backend first generates a workload, then gives each compatible policy the same jobs, the same renewable profile, and the same evaluation horizon. It returns both the totals and a record for each job. The frontend uses those records to draw the arrival, start, finish, and deadline on the same scale. Where a job has no finish time, it shows the actual status, such as queued, running, or unreleased.

The app separates the current simulation settings from the archived experiment. The saved replays use five servers, fixed runtime, and one dispatch per tick so the historical checkpoints can run under their intended settings. A current custom run can use capacity-filling dispatch or the hardware model. When an archived policy is incompatible with that configuration, the comparison explains which settings it requires.

### What was implemented and demonstrated · 3:45–5:30

*Show the Simulation and Dashboard pages, then switch to the saved low-load comparison and select Job 0. Allow about 25 seconds for the screen changes and pointing.*

In the dashboard you can see completion counts, deadline outcomes, grid electricity, and server utilization from the run. I also put browser tests around the workflows that matter to the demo. They cover running a simulation, moving to its job list, reopening saved results, and seeing the custom and saved comparisons.

Here is Job Zero in the saved low-load replay. Immediate EDF starts it at zero seconds and finishes at nine. Renewable EDF starts it at thirteen and finishes at twenty-two. The deadline is thirty-one seconds, so both finish on time. The renewable curve shows the supply available over the job's timeline. The table above gives the energy and service totals for the entire workload. The job is a concrete example of what changed, and we use repeated experiments to judge how often that change helps.

The dashboard gives us a way to inspect the outcome. Arjun will explain how GreenSched produces the job times, deadlines, and energy values we just saw.

*Files to have ready for questions.* [`api/main.py`](api/main.py) · [`Simulation.jsx`](frontend/src/pages/Simulation.jsx) · [`SavedReplay.jsx`](frontend/src/components/SavedReplay.jsx) · [`workflows.spec.js`](frontend/e2e/workflows.spec.js) · [Replay numbers](PROJECT_REPORT.md#live-demonstration)

## 2. Arjun Mahadev Munde · Simulator, runtime, and energy modeling

### Work done · 0:00–1:00

My contribution covered the data center simulator. I worked on the representation of jobs and servers, the rules for advancing time, and the calculations for deadline performance and electricity. This is the part that takes a scheduling decision from the previous screen and works out what follows. It decides whether the job fits, how far it progresses, when it releases its resources, and how that affects the other jobs in the queue.

I also worked on the hardware runtime mode. A job's execution can depend on its CPU share and how much memory bandwidth it shares with other jobs. In this mode the simulator models those effects and estimates remaining time from observed progress.

### Impact · 1:00–1:50

The simulator gives all schedulers a common way to measure outcomes. If two jobs run under the same conditions, we apply the same timing, resource, and electricity calculations to both. This matters because a simulator setting can affect what appears to be a scheduler weakness. A limit on how many jobs we can start in one tick, for example, can make a workload miss deadlines even when the servers have room for it.

The simulator also makes clear where a grid electricity saving comes from. A job can shift to a time when renewables supply more of the load. The grid contribution can go down while the servers still use the same total electricity to finish the work.

### How it was done · 1:50–3:45

A job carries an arrival time, CPU and memory requests, and an absolute deadline. Internally it also carries an amount of work. The scheduler sees the requests and deadline information while the simulator uses that internal work to track execution. At a dispatch tick, jobs that have arrived can enter the queue. A job starts only on a server with enough CPU and memory. Once it starts, it runs to completion or until the evaluation ends. When it finishes, the server can reuse its resources.

Between ticks, the engine advances the work. If a job finishes partway through the interval, the engine splits the interval there, releases the resources, and recalculates electricity for the remaining time. The benchmark preserves the original setting of one start per simulated second. The current capacity-filling mode can start several feasible jobs on the same tick. The results also distinguish jobs that were requested from jobs that arrived and from jobs that were still running, queued, or unreleased at the cutoff.

For energy, the model starts from idle power, adds a component based on CPU and memory utilization, and multiplies by elapsed time. The renewable profile provides the available share. When a renewable capacity limit is set, renewable energy can cover only as much of that demand as the modeled supply allows. The remainder comes from the grid.

### What was implemented and demonstrated · 3:45–5:30

*Show the simultaneous-arrival test. Point to the three jobs and three available servers. Allow about 25 seconds to walk through the starts.*

Here are three jobs that arrive together. Each takes two seconds and has a two-second deadline. With one start per tick, they start at zero, one, and two seconds. Only the first meets its deadline. In capacity-filling mode we can start all three at zero because three servers are available. All three then finish exactly at their deadlines. We also tested fractional completion times and fractional memory requests so rounding at a boundary does not incorrectly mark a job late or reject a job that fits.

In hardware mode, the modeled rate is constrained by compute and shared bandwidth. The runtime estimator updates as the job processes inputs, giving more weight to recent progress. That lets us study how estimates influence waiting decisions. The rates and power values are modeled assumptions and can be calibrated with measurements from a testbed.

The simulator defines what happens after we start a job. Shreyas will explain how each policy makes that start-or-wait decision.

*Files to have ready for questions.* [`simulator.py`](simulation/simulator.py) · [`datacenter.py`](environment/datacenter.py) · [`runtime_model.py`](environment/runtime_model.py) · [`energy_model.py`](simulation/energy_model.py) · [`test_parallel_dispatch.py`](tests/test_parallel_dispatch.py)

## 3. Shreyas Parshuram Nalavade · Scheduling policies and reinforcement learning

### Work done · 0:00–1:00

My contribution covered the scheduling policies and the reinforcement learning pipeline. I worked on the rules that choose jobs and servers, the training environment for the learned policies, and the guard that can override a decision to wait. The question for this part was practical. When a job can run now, under what conditions is it worth delaying it for a more favorable renewable supply?

We used four rule-based schedulers and tested learned variants using PPO and DQN. Both learning algorithms work with the same simulator. For the archived timing experiment, they make a binary decision about whether to start the candidate that EDF has identified or wait for the next tick.

### Impact · 1:00–1:50

This design makes the role of reinforcement learning clear. EDF handles job priority and feasible placement. The agent's contribution is deciding when to release that job. By keeping those responsibilities consistent, we can ask whether learned waiting adds value over simply starting the EDF candidate immediately. We can also compare it with a renewable threshold rule that is easy to explain.

The guard makes a specific service trade-off explicit. If the selected job is already urgent or has been waiting long enough, a learned wait can be overridden. That helps limit deliberate delay. A job can still wait while every suitable server is full, and the exact remaining runtime may be uncertain.

### How it was done · 1:50–3:50

Round Robin rotates through servers, and Greedy Least Loaded chooses an eligible server with the lightest load. EDF stands for Earliest Deadline First. Our EDF checks whether a job fits and prioritizes the feasible job with the nearest deadline. The archived Renewable EDF rule can defer that job when renewable availability is below thirty-five percent and more than eighteen seconds remain before its deadline. The current capacity-filling rule also considers queue pressure and whether renewable availability is likely to improve within its short look-ahead.

To train the timing agent, I used a Gymnasium environment around the simulator. It provides observations such as server utilization, renewable availability, the candidate's CPU and memory requests, and time remaining to its deadline. The augmented variants also see how many jobs are queued and how long the oldest has waited. The reward encourages finished work and penalizes grid electricity, missed deadlines, and work left unfinished at the horizon.

PPO updates a policy from scheduling experience. DQN learns an expected return for each of the two actions and trains from a stored replay buffer. Both are evaluated on the same dispatch-or-wait problem. In the archived guarded setup, a wait is overridden for a feasible candidate when eighteen seconds or less remain until its deadline, or when it has queued for at least ten seconds.

### What was implemented and demonstrated · 3:50–5:30

*Show the high-load replay for Job 21. Point to the deadline marker and the two finish times. Allow about 25 seconds for the timeline.*

This is the case where waiting has a cost. Immediate EDF finishes Job Twenty-One at twenty-nine seconds. Renewable EDF finishes it at thirty-six seconds. Its deadline is thirty-four point seven five seconds. Starting at a time with better renewable availability helped the energy profile, but this particular job missed its deadline. This example is from the two EDF rules and illustrates the decision the learned agent has to handle.

The training code saves checkpoints and records the seed and settings. For a DQN resume it verifies that the replay buffer matches the checkpoint. The archived comparison uses three seeds for each of three model families, giving nine checkpoints. One seed can be good while another from the same family struggles, so we review the full set. The rule and environment tests cover feasible selection, guard overrides, and rewards across an episode.

Aryan will show how we compared those policies and what the results allow us to conclude.

*Files to have ready for questions.* [`edf.py`](schedulers/edf.py) · [`dispatch_guard.py`](schedulers/dispatch_guard.py) · [`datacenter_env.py`](rl/datacenter_env.py) · [`train_ppo.py`](rl/train_ppo.py) · [Checkpoint results](demo/confirmation/report.md)

## 4. Aryan Nitin Narkhede · Workloads, evaluation, and reproducibility

### Work done · 0:00–1:00

My contribution covered workload preparation, matched experiments, and analysis of the results. I worked on converting public Google Borg task records into replayable workloads, defining how each policy was compared, and preserving the evidence behind the reported numbers. The goal was to answer a stronger question than whether one policy looked good in a demo. We wanted to know whether it used less modeled grid electricity under controlled conditions and what happened to job service when it did.

I also covered the separation between the historical Phase Five C confirmation study and the newer sensitivity experiments. That lets someone reproduce a result using the right workload, checkpoint, and dispatch settings.

### Impact · 1:00–1:50

This work makes a comparison fair and a claim checkable. If one scheduler sees an easier workload, a longer horizon, or a more favorable renewable curve, its energy result cannot tell us what the policy contributed. For every matched case, we therefore hold those inputs fixed across policies. We also preserve cases where an energy saving coincided with worse service. That is part of the result and important when deciding what the scheduler is suitable for.

### How it was done · 1:50–3:40

*Show `workload_summary.json` and the train, validation, and test files. Then open the archived confirmation table.*

For the trace-derived workloads, the importer kept supported task lifecycles with a submit, start, and finish record. It separated training, validation, and test windows and excluded collections that overlapped the splits. The workload summary shows two hundred and seventeen retained tasks for training, fifty-one for validation, and eighty-two for the original test window. In replay, we preserve the relative arrival pattern and resource requests after scaling them to the simulator. The deadlines and renewable profiles are supplied by the project.

The final confirmation study used eighty synthetic cases and twenty replays of one separate hundred-task Borg window. The synthetic cases varied load, deadline flexibility, and renewable availability. Twelve policies, including three reference rules and nine learned checkpoints, ran across a hundred matched cases for a total of twelve hundred policy runs.

The split serves a practical purpose. Training supplies experience to the agent, and validation guides the choice of policy settings. We freeze those choices before confirmation so the final cases can tell us how the selected policies behave on workloads they have not seen during tuning.

To pass the service screen, a policy had to complete at least as many jobs as Immediate EDF and keep its on-time rate within two percentage points of that reference in every scenario, after pooling the repetitions within each scenario. The energy metric was grid watt-hours divided by completed jobs over the evaluation horizon. We read that number alongside completions and deadline performance.

### What was implemented and demonstrated · 3:40–5:35

*Point to the synthetic result, the high-load service gap, and the Borg columns. Allow about 20 seconds to let the examiner read the table.*

Across the synthetic cases, Renewable EDF used two point five eight percent less grid electricity per completed job. Both EDF policies completed all two thousand eight hundred and eighty jobs and used the same modeled total server electricity. The electricity mix changed. In the high-load, tight-deadline scenario with varying supply, the on-time rate dropped from eighty-five point five six percent to seventy-eight point zero six percent. That missed the service target.

Guarded PPO and Augmented DQN passed in two of their three seeds. Augmented PPO passed in one. The best passing Guarded PPO checkpoint saved one point zero one percent on synthetic cases, and the passing learned checkpoints had essentially unchanged or slightly higher grid use on the Borg replays. Those replays vary simulated deadlines and renewable profiles over one observed workload window.

We preserved the per-run tables, settings, and checkpoint hashes so those figures can be traced back to the experiment. The newer sensitivity runner can vary the renewable curve's starting phase and compare runtime-aware and runtime-blind policies under the same synthetic hardware assumptions. Our conclusion is that flexible work can be shifted toward renewables in the modeled conditions, and deadline performance determines when that trade-off is acceptable. Thank you.

*Files to have ready for questions.* [`borg_workloads.py`](evaluation/borg_workloads.py) · [`workload_summary.json`](results/borg_workloads/workload_summary.json) · [`confirmation.py`](evaluation/confirmation.py) · [`dispatch_sensitivity.py`](evaluation/dispatch_sensitivity.py) · [Archived run records](demo/confirmation/runs.csv) · [Research report](PROJECT_REPORT.md)

## Glossary for the examination

| Term | Explanation in GreenSched |
| --- | --- |
| **Batch job** | Work such as report generation or offline processing that can wait for a suitable start time within its deadline. |
| **Workload** | The full set of jobs and their arrival times, resource requests, deadlines, and work requirements in a run. |
| **Arrival, dispatch, and completion** | Arrival is when the job becomes available. Dispatch is when a scheduler starts it on a suitable server. Completion is when the work finishes. |
| **Dispatch tick** | A decision point one simulated second apart. The archived mode allows one job start per tick. Capacity-filling mode can start multiple feasible jobs at the same tick. |
| **Feasible job** | A job whose requested CPU and memory fit on at least one currently eligible server. |
| **Absolute deadline** | The latest on-time completion timestamp, computed from the job's arrival time plus its allowed time budget. A finish exactly at the deadline is on time. |
| **Urgency margin** | A threshold on remaining time to the deadline. At or below this threshold, the policy prioritizes starting the feasible job. |
| **Queue, queue age, and deferral** | The queue holds released jobs waiting to start. Queue age is time since arrival. Deferral is a deliberate decision to postpone a feasible start. |
| **Evaluation horizon** | The simulated finishing time of the observation window. Jobs can remain queued, running, or unreleased at that cutoff. |
| **Fixed runtime and hardware runtime** | Fixed runtime uses a reference rate to process work. Hardware runtime models CPU throughput and shared bandwidth and can estimate runtime from progress. |
| **EMA** | Exponential moving average. The runtime estimator smooths observed processing rates while giving more weight to recent progress. |
| **Renewable availability** | The modeled renewable fraction or level at a given time. With a capacity limit, actual renewable energy used is also capped by the available supply. |
| **Grid electricity per completed job** | Modeled grid energy consumed over the horizon, expressed in watt-hours and divided by the number of jobs that finished. |
| **kW, kWh, and Wh** | Kilowatts measure power. Kilowatt-hours and watt-hours measure energy. One kWh equals one thousand Wh. |
| **EDF, Immediate EDF, and Renewable EDF** | Earliest Deadline First gives priority to the nearest deadline among feasible jobs. Immediate EDF starts the selected job at the first eligible decision. Renewable EDF can defer under its renewable and service rules. |
| **Round Robin and Greedy Least Loaded** | Round Robin rotates through servers. Greedy Least Loaded chooses the eligible server with the lowest combined CPU and memory utilization. |
| **Heuristic and baseline** | A heuristic is a rule used to pick a scheduling action. A baseline is a reference policy used to judge other policies. The main benchmark baseline is Immediate EDF. |
| **Reinforcement learning and Gymnasium** | Reinforcement learning trains an agent through actions and rewards. Gymnasium provides the interface between that agent and the simulator. |
| **Observation, action, reward, and episode** | The observation is what the agent can see. The action is start or wait. The reward scores the consequences. An episode is one simulation experience. |
| **PPO and DQN** | Proximal Policy Optimization updates a policy based on experience. Deep Q-Network estimates the expected return of each action. |
| **Dispatch guard** | A rule that can override a wait for a feasible EDF candidate. It acts on avoidable waiting when capacity is available. |
| **Seed, checkpoint, and replay buffer** | A seed controls reproducible random choices. A checkpoint stores a trained model. A replay buffer stores earlier experiences for DQN training. |
| **Google Borg trace and workload split** | The trace is a public record of task activity. GreenSched processes it into separate groups for training, validation, and testing. |
| **Matched case** | A comparison in which the same jobs, renewable profile, and horizon are given to each policy. |
| **Service screen and percentage point** | The service screen checks completions and the on-time rate against a reference. A change from eighty-six percent to eighty-four percent is a drop of two percentage points. |
| **Sensitivity study** | An experiment that changes assumptions such as renewable timing or the execution model to see how strongly the outcomes depend on them. |
| **API, React, and FastAPI** | The API is the request-and-response contract. React builds the browser interface. FastAPI serves the Python endpoints. |
