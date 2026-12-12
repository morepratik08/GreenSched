# GreenSched team contributions

**Group TY_H_18**  
**Project** · Green-Energy-Aware Job Scheduling in Data Centers Using Deep Reinforcement Learning

This document proposes four equal shares of project ownership for the team listed in the group report. Each share includes technical design, implementation, verification, and an examiner-facing deliverable. The file lists identify proposed primary ownership and review responsibilities. The team should confirm individual authorship before using the allocation as a formal contribution declaration. [Group project report](TY_H_18.docx)

## Contribution overview

| Team member | Work package | Share | Main deliverable |
| --- | --- | ---: | --- |
| Pratik Dipak More | Dashboard and API integration | 25% | A working application for running simulations and inspecting policy outcomes |
| Arjun Mahadev Munde | Data center simulator, runtime, and energy modeling | 25% | A simulation engine that explains how jobs progress, miss deadlines, and consume electricity |
| Shreyas Parshuram Nalavade | Scheduling policies and reinforcement learning | 25% | Heuristic and learned dispatch policies with verifiable behavior and reproducible training |
| Aryan Nitin Narkhede | Workload preparation, benchmark evaluation, and research reproducibility | 25% | Matched experiments, interpretable results, and a reproducible research package |

The percentages weight technical complexity, integration effort, testing, and research impact equally across the four work packages. A large source file, a generated dataset, and an individual React component carry different amounts of work, so file counts serve as an ownership index.

## 1. Pratik Dipak More · Dashboard and API integration

### Summary of contribution

Owns the path from user input to visible results. This work package translates simulation and benchmark outputs into an application where users can configure a scenario, run schedulers on the same workload, inspect individual jobs, and understand what the results mean. It also covers the API contract, reliable browser behavior, and the end-to-end demonstration.

### Contribution details

1. **Design the application workflow.** Organize the Dashboard, Simulation, Jobs, Servers, and Comparison pages so users can configure a run and navigate from aggregate results to individual job and server outcomes. Give each page a stable URL and preserve valid saved runs across reloads.
2. **Connect the interface to the simulation and policy APIs.** Define and validate workload, runtime, dispatch, and renewable settings. Route requests to the appropriate scheduler, distinguish current runs from archived fixed-rate comparisons, and report incompatible checkpoint configurations with useful status messages. Apply request limits, admission checks, and remote access configuration to the API.
3. **Present comparable results and job timelines.** Show requested and completed work, deadline outcomes, unresolved jobs, modeled electricity, and actual utilization from the selected run. Build the job timeline around arrivals, starts, finishes, and deadlines, including queued, running, and unreleased jobs.
4. **Verify and demonstrate the integrated application.** Cover simulation, saved results, profile and timeline rendering, and the packaged seven-policy replay. Own the frontend setup instructions and explain how to go from a workload configuration to a traceable result during the demonstration.

### Files assigned

| Area | Files | Responsibility |
| --- | --- | --- |
| API contract and integration | `api/main.py`, `tests/test_api.py` | Simulation and comparison endpoints, validation, request budgets, readiness, and API regression tests |
| Navigation and layouts | `frontend/src/App.jsx`, `frontend/src/main.jsx`, `frontend/src/App.css`, `frontend/src/index.css`, `frontend/index.html`, `frontend/src/components/Header.jsx`, `frontend/src/components/Sidebar.jsx` | Route behavior, page layout, styling, and entry points |
| Simulation and results pages | `frontend/src/pages/Simulation.jsx`, `frontend/src/pages/Dashboard.jsx`, `frontend/src/pages/Jobs.jsx`, `frontend/src/pages/Servers.jsx`, `frontend/src/components/WorkloadFields.jsx`, `frontend/src/workloadConfig.js`, `frontend/src/simulationResult.js` | Configuration, run summaries, server and job views, and saved-result validation |
| Visualizations and reusable displays | `frontend/src/charts/RenewableChart.jsx`, `frontend/src/charts/ServerUtilizationChart.jsx`, `frontend/src/components/JobTable.jsx`, `frontend/src/components/ServerCard.jsx`, `frontend/src/components/StatCard.jsx` | Charts and tables backed by simulation results |
| Comparison and archived results | `frontend/src/pages/Comparison.jsx`, `frontend/src/components/SavedReplay.jsx`, `frontend/src/components/SavedReplay.css`, `frontend/src/components/ConfirmationResults.jsx`, `frontend/src/comparisonPolicies.js` | Policy comparison, replay controls and timelines, and research results display |
| Frontend delivery and testing | `frontend/vite.config.js`, `frontend/package.json`, `frontend/package-lock.json`, `frontend/eslint.config.js`, `frontend/playwright.config.js`, `frontend/e2e/workflows.spec.js`, `frontend/README.md` | Frontend proxy, dependency management, linting, browser tests, and setup instructions |

**Demonstration deliverable.** Run a custom simulation, inspect the corresponding server and job views, then open a comparison and explain one job timeline.

## 2. Arjun Mahadev Munde · Data center simulator, runtime, and energy modeling

### Summary of contribution

Owns the simulation engine that powers the application and the experiments. This work package determines when jobs arrive and run, how server capacity is allocated, and how deadline and electricity outcomes are calculated. It also covers the synthetic hardware model and the checks that keep resource and timing calculations consistent.

### Contribution details

1. **Implement the data center and job lifecycle.** Model jobs, server resource reservations, execution progress, completion, and resource release. Keep the actual amount of work private to the simulator while exposing the information schedulers need to make a decision.
2. **Define simulation time and result accounting.** Support the archived one-dispatch-per-tick behavior and current capacity-filling dispatch. Report requested, released, running, queued, completed, rejected, and unreleased work. Verify arrivals near the cutoff, deadline equality, and fractional capacity boundaries.
3. **Model electricity and renewable supply.** Calculate server electricity from resource utilization and integrate it over simulated time. Support flat, phased, and supplied renewable profiles, with an optional renewable supply cap and facility power multiplier. Explain the difference between total modeled electricity and the grid-supplied portion.
4. **Implement and verify synthetic hardware execution.** Model CPU throughput, shared cache and memory bandwidth, and give policies runtime estimates based on observed progress. Verify resource contention, prediction updates, and boundary conditions. Document where physical measurements would be needed to calibrate the model.

### Files assigned

| Area | Files | Responsibility |
| --- | --- | --- |
| Core entities and execution | `environment/job.py`, `environment/server.py`, `environment/datacenter.py` | Job inputs, CPU and memory admission, execution progress, completion, and runtime records |
| Simulation loop and output metrics | `simulation/simulator.py`, `tests/test_simulator.py`, `tests/test_parallel_dispatch.py` | Dispatch ticks, workload lifecycle, deadline accounting, capacity filling, and horizon-aware metrics |
| Synthetic workload generation | `simulation/job_generator.py`, `tests/test_job_generator.py` | Seeded synthetic jobs with configurable arrivals and deadlines |
| Runtime and estimation | `environment/runtime_model.py`, `tests/test_runtime_model.py` | Hardware throughput, bandwidth sharing, and progress-based estimates |
| Energy and renewables | `simulation/energy_model.py`, `simulation/renewable_model.py`, `tests/test_energy_model.py`, `tests/test_renewable_model.py` | Electricity accounting, renewable profiles, and energy model checks |
| Model and lifecycle verification | `tests/test_job.py`, `tests/test_server.py`, `tests/test_datacenter.py`, `tests/test_deadlines.py`, `tests/test_diagnostics.py` | Unit tests and cross-component diagnostics for the simulator |

**Demonstration deliverable.** Show how capacity-filling dispatch changes a simultaneous-arrival example, then explain the runtime estimate and energy figures for the same run.

## 3. Shreyas Parshuram Nalavade · Scheduling policies and reinforcement learning

### Summary of contribution

Owns the decision-making layer that determines which feasible jobs to dispatch and when. This work package combines conventional scheduling, renewable-aware earliest-deadline-first scheduling, and the reinforcement-learning environment and training pipeline. It supplies policies with clear behavior, trained checkpoints, and an explanation of the trade-off between waiting for renewable electricity and preserving service.

### Contribution details

1. **Define the scheduling decisions.** Implement the policy interface and maintain the Round Robin, Greedy Least Loaded, Immediate EDF, and Renewable EDF rules. Verify job ordering, feasible server selection, and controlled deferral when renewable availability and deadline slack justify waiting.
2. **Build the reinforcement-learning environment.** Connect Gymnasium to the shared simulator. Define the observations, dispatch-or-wait actions, rewards, terminal penalties, and optional queue and hardware context. Test how decisions affect job outcomes and rewards under the same workload.
3. **Train and preserve PPO and DQN policies.** Configure seeded training episodes, policy variants, checkpoints, and metadata. Verify the pairing of DQN checkpoints and replay buffers during resume. Maintain the model artifacts used by the archived demonstration and explain their required execution settings.
4. **Validate intentional deferral and service behavior.** Exercise the dispatch guard and compare learned waiting against timing baselines. Explain that the guard acts when a candidate is feasible, and show how the trained policies differ across seeds, workload conditions, and observation variants.

### Files assigned

| Area | Files | Responsibility |
| --- | --- | --- |
| Policy interface and heuristics | `schedulers/base.py`, `schedulers/round_robin.py`, `schedulers/greedy.py`, `schedulers/edf.py`, `tests/test_schedulers.py`, `tests/test_edf.py` | Scheduling decisions, rule implementations, feasibility checks, and heuristic behavior tests |
| Dispatch protection and its validation | `schedulers/dispatch_guard.py`, `evaluation/wait_guard_validation.py`, `tests/test_dispatch_guard.py` | Wait overrides, guard-only comparisons, and service-screen logic |
| Gymnasium environment | `rl/datacenter_env.py`, `tests/test_datacenter_env.py`, `tests/test_env_dynamics.py`, `tests/test_reward_dynamics.py`, `tests/test_full_episode.py` | Observations, actions, rewards, episode dynamics, and simulator integration |
| Model training and variants | `rl/train_ppo.py`, `rl/training_workloads.py`, `evaluation/model_improvement.py`, `tests/test_model_improvement.py` | PPO and DQN training, seeded episode selection, checkpoint verification, and variant comparisons |
| Archived Guarded PPO outputs | `demo/checkpoints/ppo_guarded_seed_42.zip`, `demo/checkpoints/ppo_guarded_seed_43.zip`, `demo/checkpoints/ppo_guarded_seed_44.zip` | Three packaged Guarded PPO checkpoints |
| Archived Augmented PPO outputs | `demo/checkpoints/ppo_guarded_augmented_seed_42.zip`, `demo/checkpoints/ppo_guarded_augmented_seed_43.zip`, `demo/checkpoints/ppo_guarded_augmented_seed_44.zip` | Three packaged Augmented PPO checkpoints |
| Archived Augmented DQN outputs | `demo/checkpoints/dqn_guarded_augmented_seed_42.zip`, `demo/checkpoints/dqn_guarded_augmented_seed_43.zip`, `demo/checkpoints/dqn_guarded_augmented_seed_44.zip` | Three packaged Augmented DQN checkpoints |

**Demonstration deliverable.** Explain what the agent observes, show one dispatch-or-wait decision, and use the benchmark to explain how and why results vary by training seed.

## 4. Aryan Nitin Narkhede · Workload preparation, benchmark evaluation, and research reproducibility

### Summary of contribution

Owns the research pipeline that turns synthetic inputs and Google Borg traces into defensible comparisons. This work package prepares workload splits, defines matched experiments, checks result provenance, and writes the evidence behind the project’s conclusions. It also covers the distinction between the archived Phase 5C benchmark and current dispatch and hardware sensitivity studies.

### Contribution details

1. **Prepare and validate trace-derived workloads.** Filter supported task lifecycles, construct disjoint training, validation, and test windows, and transform trace timing and resource requests for replay. Summarize which tasks were included, how the trace-derived workloads differ from synthetic inputs, and which replay assumptions matter.
2. **Design fair, paired experiments.** Hold inputs and horizons constant across policies. Evaluate multiple seeds, workload pressures, and renewable profiles. Compare service and grid electricity together, including per-case losses, deadline rates, and unfinished work.
3. **Make the evidence reproducible.** Preserve study settings and model hashes, produce per-run and summary tables, and verify the archive used by the dashboard. Maintain the experimental setup and automated checks so the team can reproduce a reported figure and identify the configuration it came from.
4. **Write and defend the results.** Explain the energy and service trade-offs, the limited number of independent Borg workload windows, and the separation between measured outcomes in the simulator and claims that would require a testbed. Keep the current sensitivity study and historical Phase 5C evidence distinguishable in the report.

### Files assigned

| Area | Files | Responsibility |
| --- | --- | --- |
| Borg preparation and replay | `evaluation/borg_workloads.py`, `simulation/trace_workload.py`, `tests/test_borg_workloads.py` | Task filtering, workload splits, replay conversion, and data checks |
| Generated Borg workloads | `results/borg_workloads/train.json`, `results/borg_workloads/validation.json`, `results/borg_workloads/test.json`, `results/borg_workloads/workload_summary.json` | Local outputs of trace preparation and workload characterization |
| Benchmark and sensitivity design | `evaluation/synthetic_heuristics.py`, `evaluation/ppo_evaluation.py`, `evaluation/confirmation.py`, `evaluation/dispatch_sensitivity.py`, `tests/test_ppo_evaluation.py` | Case pairing, baselines, outcome aggregation, provenance, and sensitivity experiments |
| Archived research inputs and results | `demo/confirmation/borg_confirmation.json`, `demo/confirmation/study.json`, `demo/confirmation/runs.csv`, `demo/confirmation/summary.csv`, `demo/confirmation/service_screen.csv`, `demo/confirmation/family_summary.csv`, `demo/confirmation/dashboard.json`, `demo/confirmation/report.md` | Preserved workload, study settings, per-policy outcomes, and dashboard snapshot |
| Research delivery and quality checks | `api/benchmark.py`, `.gitattributes`, `.github/workflows/checks.yml`, `requirements.txt`, `README.md`, `PROJECT_REPORT.md` | Archive integrity, reproducible setup, automated verification, and research interpretation |

**Demonstration deliverable.** Trace one headline result to the per-case data and explain the service threshold, the modeled electricity result, and the conditions under which it applies.

## Shared integration and review

| Handoff | What both owners verify |
| --- | --- |
| Arjun → Shreyas | Simulator and scheduler interfaces agree on available job information, resource feasibility, time, and outcomes. |
| Shreyas → Aryan | The evaluator uses the correct policy variant, training seed, observation settings, and checkpoint for each run. |
| Aryan → Pratik | The dashboard identifies the relevant experiment and presents the correct totals, service comparisons, and archived results. |
| Pratik → Arjun | Results shown in the app reconcile with simulator records for the submitted workload and horizon. |

Each member presents their own part of the system and reviews the adjacent handoffs. The team shares review of `PROJECT_POA.md`, `EXAMINER_PRESENTATION.md`, and the final report so the project description, demonstration, and evidence use consistent settings and terminology.
