# GreenSched

GreenSched simulates how scheduling flexible data center jobs changes modeled grid electricity and deadline performance. The dashboard runs simulations, compares dispatch policies on matched inputs, and shows individual job outcomes.

## Run locally

Use Python 3.12 and Node.js 24. From the project root, create an isolated Python environment and install the dependencies.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

In a second terminal, run the frontend.

```powershell
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

Open the dashboard at [http://127.0.0.1:5173](http://127.0.0.1:5173). Vite forwards `/api` to the local backend. `GET /health` reports process liveness and `GET /ready` verifies the packaged demo. For a different backend address, set `GREENSCHED_API_PROXY` for Vite. A production server should proxy the same `/api` path or build with `VITE_API_BASE_URL` and configure `GREENSCHED_ORIGINS` on the API. Keep the API on loopback for a local demo. For remote use, set `GREENSCHED_API_TOKEN` at the server and use authenticated HTTPS access, with credentials held by the caller or an authenticated reverse proxy. Request and concurrency budgets apply per worker.

## Simulation and archived benchmark

- **Simulation** fills available capacity at each one-second dispatch tick by default and records requested, released, rejected, and unfinished work. On-time performance uses requested jobs in the dashboard. Single dispatch remains available to reproduce the archived study.
- **Comparison** uses one workload and horizon for all selected policies. The saved replays reproduce the fixed-rate Phase 5C setting. The packaged PPO and DQN checkpoints require five servers, fixed runtime, single dispatch, and default power settings. The dashboard shows the archived results separately from live runs.
- **Hardware mode** uses synthetic CPU throughput, shared cache and memory bandwidth, and progress-based runtime estimates. You can set per-server idle and maximum power and an optional facility power multiplier. A renewable capacity limit caps the electricity that can come from renewables. The API also accepts a full renewable time series in `renewable_profile` with one fraction per simulated second.
- The original Phase 5C results and workload are checked into `demo/confirmation/`. The application verifies the nine model files against `study.json` before loading. Treat the packaged study directory and model files as trusted release inputs. The study measured simulated electricity and the Borg replay preserves selected trace timings with simulated deadlines. [Research report](PROJECT_REPORT.md) · [Archived study manifest](demo/confirmation/study.json)

## Run the checks

```powershell
python -m pytest -q
cd frontend
npm run lint
npm run build
npx playwright install chromium
npm test
```

The browser tests start their own local API and frontend on ports 8015 and 5185. Set `PLAYWRIGHT_CHROMIUM_EXECUTABLE` to use an installed Chromium-based browser.

## Run a new sensitivity study

```powershell
python -m evaluation.dispatch_sensitivity --output results/dispatch_fixed
python -m evaluation.dispatch_sensitivity --hardware --output results/dispatch_hardware
```

The studies test six renewable start phases and two flat profiles, compare single dispatch with capacity-filling policies, and report both paired and absolute service outcomes. The hardware study includes a runtime-blind rule under the same execution model. Use `--borg PATH` for each prepared, disjoint evaluation window and `--renewable-series PATH` for a JSON array of measured fractions. The results include per-case service, completion and energy outcomes. Rate and power calibration still require measured hardware data, and broader trace claims require representative independent windows. The archived PPO and DQN results apply to the original observation space and evaluation settings.

For a new hardware-context training run, use `python -m rl.train_ppo --synthetic-hardware --context-features --variant guarded --output results/hardware_policy`. The `--queue-features` and `--extended-borg` overrides let fixed-rate studies vary those inputs independently. Resume new runs with their recorded checkpoint manifest and, for DQN, the matching replay buffer. Resuming starts a new rollout with the restored model state and replay data.

The original synthetic tuning sweep defaults to Immediate EDF when no active rule meets validation. Use `--exploratory-rule` with `evaluation.synthetic_heuristics` to reproduce the earlier experimental selection.
