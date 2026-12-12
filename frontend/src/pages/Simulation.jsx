import { useState } from "react";
import { API_URL, POLICY_NAMES, readApiResponse } from "../comparisonPolicies";
import WorkloadFields from "../components/WorkloadFields";
import { saveLatestResult } from "../simulationResult";
import { initialWorkload, workloadPayload } from "../workloadConfig";

const energyLabel = (value) => value.toFixed(6) + " kWh";

function RuntimeMetrics({ results }) {
  if (!results.hardware_runtime) return null;
  const predicted = results.completion_records.filter((row) => Number.isFinite(row.estimated_runtime_at_start)
    && Number.isFinite(row.modeled_runtime_at_start));
  const meanError = (field) => (predicted.reduce((sum, row) => sum + Math.abs(row[field] - row.runtime), 0)
    / predicted.length).toFixed(2);
  const revised = predicted.filter((row) => Number.isFinite(row.first_revised_runtime));
  const revisedError = revised.length ? revised.reduce((sum, row) => sum + Math.abs(row.first_revised_runtime - row.runtime), 0)
    / revised.length : null;
  return (
    <div className="result-item">
      <span>Initial runtime estimate error · EMA / modeled</span>
      <strong>{predicted.length ? meanError("estimated_runtime_at_start") + " / " + meanError("modeled_runtime_at_start") + " s" : "—"}</strong>
      <span>{predicted.length} completed jobs · {results.running_runtime_estimates?.length ?? 0} ongoing estimates</span>
      {revisedError !== null && <span>First progress update · {revisedError.toFixed(2)} s mean error across {revised.length} jobs</span>}
    </div>
  );
}

export default function Simulation({ onResult }) {
  const [scheduler, setScheduler] = useState("round_robin");
  const [draft, setDraft] = useState(() => initialWorkload(4));
  const [results, setResults] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function runSimulation(event) {
    event.preventDefault();
    setLoading(true);
    setError("");
    setNotice("");
    try {
      const response = await fetch(API_URL + "/simulate", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...workloadPayload(draft), scheduler }),
        signal: AbortSignal.timeout(35000),
      });
      const data = await readApiResponse(response);
      if (!saveLatestResult(data)) setNotice("This browser could not save the result across reloads.");
      setResults(data);
      onResult(data);
    } catch (error) {
      setError(error.name === "TimeoutError" ? "The simulation request timed out." : error.message);
    } finally {
      setLoading(false);
    }
  }

  const metrics = results ? [
    ["Scheduler", POLICY_NAMES[results.scheduler]],
    ["Completed / requested", results.completed_jobs + " / " + results.requested_jobs],
    ["On time / requested", results.on_time_jobs + " / " + results.requested_jobs],
    ["Deadline violations", results.deadline_violations],
    ["Queued / running / unreleased", [results.queued_jobs, results.running_jobs, results.unreleased_jobs].join(" / ")],
    ["Rejected", results.rejected_jobs],
    ["Total server energy", energyLabel(results.total_energy_kwh)],
    ["Grid energy", energyLabel(results.grid_energy_kwh)],
    ["Renewable energy", energyLabel(results.renewable_energy_kwh)],
    ["Horizon / active time", results.simulation_time.toFixed(2) + " / " + results.active_seconds.toFixed(2) + " s"],
    ["Average CPU utilization", results.average_cpu_utilization.toFixed(2) + "%"],
    ["Average memory utilization", results.average_memory_utilization.toFixed(2) + "%"],
  ] : [];

  return (
    <div className="simulation-layout">
      <section className="simulation-card">
        <h2>Simulation configuration</h2>
        <form onSubmit={runSimulation}>
          <fieldset disabled={loading}>
            <label className="form-group">
              Scheduler
              <select value={scheduler} onChange={(event) => setScheduler(event.target.value)}>
                {["round_robin", "greedy", "edf", "renewable_edf"].map((name) => (
                  <option value={name} key={name}>{POLICY_NAMES[name]}</option>
                ))}
              </select>
            </label>
            <WorkloadFields draft={draft} setDraft={setDraft} minimumJobs={0} />
            <button type="submit" className="run-button">{loading ? "Running…" : "Run simulation"}</button>
          </fieldset>
        </form>
        {error && <p role="alert" className="error-message">{error}</p>}
        {notice && <p role="status">{notice}</p>}
      </section>
      <section className="simulation-card" aria-live="polite" aria-busy={loading}>
        <h2>Simulation results</h2>
        {results ? (
          <>
            <p>Seed {results.seed} · {results.servers} servers · {results.dispatch_mode} dispatch</p>
            <div className="results-grid">
              {metrics.map(([label, value]) => <div className="result-item" key={label}><span>{label}</span><strong>{value}</strong></div>)}
              <RuntimeMetrics results={results} />
            </div>
          </>
        ) : <p>{loading ? "Running simulation…" : "Run a simulation to view its results."}</p>}
      </section>
    </div>
  );
}
