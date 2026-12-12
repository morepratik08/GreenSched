const KEY = "greensched_latest_results";
const VERSION = 1;

function validResult(result) {
  const summary = ["requested_jobs", "completed_jobs", "total_energy_kwh", "simulation_time", "active_seconds",
    "renewable_utilization", "grid_energy_kwh", "horizon"];
  return result && summary.every((key) => Number.isFinite(result[key])) && result.server_utilizations
    && Object.values(result.server_utilizations).every((server) => server && Number.isFinite(server.cpu_utilization)
      && Number.isFinite(server.memory_utilization))
    && Array.isArray(result.job_records) && result.job_records.every((job) => job && Number.isInteger(job.job_id)
      && Number.isFinite(job.absolute_deadline) && typeof job.status === "string")
    && Array.isArray(result.renewable_availability) && result.renewable_availability.every(Number.isFinite);
}

function readPreviousResult(saved) {
  if (!Array.isArray(saved?.completion_records) || !Number.isInteger(saved.total_jobs)) return null;
  const result = {
    ...saved,
    requested_jobs: saved.total_jobs + (saved.unreleased_jobs ?? 0),
    unresolved_jobs: (saved.unfinished_jobs ?? 0) + (saved.unreleased_jobs ?? 0),
    active_seconds: null,
    dispatch_mode: "single",
    horizon: saved.horizon ?? saved.simulation_time,
    job_records: saved.completion_records.map((row) => ({ ...row, status: "completed" })),
    renewable_availability: [],
    previous_format: true,
  };
  return validResult({ ...result, active_seconds: 0 }) ? result : null;
}

export function readLatestResult() {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY));
    if (saved?.version === VERSION) return validResult(saved.result) ? saved.result : null;
    return readPreviousResult(saved);
  } catch {
    return null;
  }
}

export function saveLatestResult(result) {
  if (!validResult(result)) throw new Error("The server returned an incomplete simulation result.");
  try {
    localStorage.setItem(KEY, JSON.stringify({ version: VERSION, result }));
    return true;
  } catch {
    return false;
  }
}
