# GreenSched Phase 5C confirmation

The CPU benchmark completed 1,200 paired policy runs. It used eight synthetic scenarios and two renewable profiles for ten replays each. The Borg profiles share one observed 100-task window. Borg deadlines and both energy profiles are simulated.

A policy meets the service target when it preserves completions and stays within two percentage points of immediate EDF's on-time rate in every scenario, aggregating the ten repetitions within each scenario.

| Family | Seeds meeting service target | Worst on-time gap versus EDF |
| --- | ---: | ---: |
| ppo_guarded | 2/3 | -5.28 pp |
| ppo_guarded_augmented | 1/3 | -8.61 pp |
| dqn_guarded_augmented | 2/3 | -7.50 pp |

## Grid electricity among policies meeting the service target

| Workload | Policy | Grid Wh per completed job | Change versus EDF |
| --- | --- | ---: | ---: |
| synthetic | edf | 0.62271 | +0.00% |
| borg | edf | 0.49722 | +0.00% |
| synthetic | ppo_guarded_seed_42 | 0.62209 | -0.10% |
| synthetic | ppo_guarded_seed_44 | 0.61645 | -1.01% |
| synthetic | ppo_guarded_augmented_seed_42 | 0.62271 | +0.00% |
| synthetic | dqn_guarded_augmented_seed_42 | 0.61923 | -0.56% |
| synthetic | dqn_guarded_augmented_seed_44 | 0.61944 | -0.52% |
| borg | ppo_guarded_seed_42 | 0.49746 | +0.05% |
| borg | ppo_guarded_seed_44 | 0.49724 | +0.00% |
| borg | ppo_guarded_augmented_seed_42 | 0.49722 | +0.00% |
| borg | dqn_guarded_augmented_seed_42 | 0.49779 | +0.11% |
| borg | dqn_guarded_augmented_seed_44 | 0.49746 | +0.05% |

[Per-case runs](runs.csv) · [Scenario summaries](summary.csv) · [Service screen](service_screen.csv) · [Family summaries](family_summary.csv) · [Frozen inputs](study.json)
