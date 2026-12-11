import { useState } from "react";
import { API_URL, POLICY_NAMES } from "../comparisonPolicies";
import "./SavedReplay.css";

const SCENARIOS = [
  ["low_load", "Low load · tight deadlines"],
  ["high_load", "High load · tight deadlines"],
  ["custom", "Custom workload"],
];

function timeLabel(seconds) {
  return seconds.toLocaleString(undefined, { maximumFractionDigits: 2 });
}

function PolicyMetrics({ replay }) {
  return (
    <div className="table-container">
      <table aria-label="Live comparison results">
        <thead>
          <tr>
            <th scope="col">Scheduler</th>
            <th scope="col">Completed</th>
            <th scope="col">On time</th>
            <th scope="col">Deadline misses</th>
            <th scope="col">Grid Wh per completed job</th>
            <th scope="col">Total Wh</th>
            <th scope="col">Renewable share</th>
            <th scope="col">Jobs/s</th>
            <th scope="col">CPU use</th>
          </tr>
        </thead>
        <tbody>
          {Object.entries(POLICY_NAMES).map(([key, label]) => {
            const data = replay?.policies[key];
            const gridWh = data?.completed_jobs ? (1000 * data.grid_energy_kwh / data.completed_jobs).toFixed(4) : "—";
            return (
              <tr key={key}>
                <th scope="row">{label}</th>
                {data ? (
                  <>
                    <td>{data.completed_jobs} / {data.total_jobs}</td>
                    <td>{data.on_time_jobs} ({(100 * data.on_time_completion_rate).toFixed(2)}%)</td>
                    <td>{data.deadline_violations}</td>
                    <td>{gridWh}</td>
                    <td>{(1000 * data.total_energy_kwh).toFixed(3)}</td>
                    <td>{(100 * data.renewable_utilization).toFixed(1)}%</td>
                    <td>{(data.completed_jobs / data.simulation_time).toFixed(3)}</td>
                    <td>{data.average_cpu_utilization.toFixed(1)}%</td>
                  </>
                ) : <td colSpan={8}>{replay?.unavailable?.[key] ?? "—"}</td>}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function JobTimeline({ replay, jobId, setJobId }) {
  const [selectedPolicy, setSelectedPolicy] = useState("renewable_edf");
  const baseline = replay.policies.edf.completion_records;
  const immediate = baseline.find((record) => record.job_id === jobId);
  const other = replay.policies[selectedPolicy].completion_records.find((record) => record.job_id === jobId);
  const arrival = immediate.arrival_time;
  const deadline = immediate.absolute_deadline;
  const from = Math.max(0, Math.floor(arrival) - 2);
  const to = Math.min(replay.config.horizon, Math.ceil(Math.max(
    deadline, immediate.completion_time, other?.completion_time ?? 0,
  )) + 2);
  const offset = (seconds) => 100 * (seconds - from) / (to - from);

  return (
    <section className="replay-timeline" aria-labelledby="replay-timeline-title">
      <div className="replay-controls">
        <h4 id="replay-timeline-title">Job timeline</h4>
        <label className="form-group">
          Job
          <select value={jobId} onChange={(event) => setJobId(Number(event.target.value))}>
            {baseline.map((row) => row.job_id).sort((a, b) => a - b).map((id) => (
              <option key={id} value={id}>Job {id}</option>
            ))}
          </select>
        </label>
        <label className="form-group">
          Compare with immediate EDF
          <select value={selectedPolicy} onChange={(event) => setSelectedPolicy(event.target.value)}>
            {Object.keys(replay.policies).filter((key) => key !== "edf").map((key) => (
              <option key={key} value={key}>{POLICY_NAMES[key]}</option>
            ))}
          </select>
        </label>
      </div>

      <div className="replay-track-label"><strong>Renewable availability</strong><span>0–100%</span></div>
      <div className="replay-profile" aria-hidden="true">
        {replay.renewable_availability.slice(from, to).map((fraction, index) => (
          <span key={from + index} style={{ height: `${100 * fraction}%` }} />
        ))}
      </div>
      <div className="replay-axis"><span>{from} s</span><span>{to} s</span></div>

      {[["edf", immediate], [selectedPolicy, other]].map(([key, record]) => {
        if (!record) {
          return (
            <div className="replay-lane" key={key}>
              <strong>{POLICY_NAMES[key]}</strong>
              <p>No completion recorded for this job.</p>
            </div>
          );
        }
        const start = record.start_time;
        const finish = record.completion_time;
        const availability = replay.renewable_availability[Math.floor(start)];

        return (
          <div className="replay-lane" key={key}>
            <div className="replay-track-label">
              <strong>{POLICY_NAMES[key]}</strong>
              <span className={record.deadline_violated ? "replay-late-label" : "replay-on-time-label"}>
                {record.deadline_violated ? "Late" : "On time"}
              </span>
            </div>
            <div className="replay-track" aria-hidden="true">
              <span className="replay-wait" style={{ left: `${offset(arrival)}%`, width: `${offset(start) - offset(arrival)}%` }} />
              <span className="replay-run" style={{ left: `${offset(start)}%`, width: `${offset(finish) - offset(start)}%` }} />
              <span className="replay-deadline" style={{ left: `${offset(deadline)}%` }} />
              <span className="replay-event replay-arrival" style={{ left: `${offset(arrival)}%` }} />
              <span className="replay-event replay-start" style={{ left: `${offset(start)}%` }} />
              <span className="replay-event replay-finish" style={{ left: `${offset(finish)}%` }} />
            </div>
            <p>
              Arrival {timeLabel(arrival)} s · Start {timeLabel(start)} s · Finish {timeLabel(finish)} s · Deadline {timeLabel(deadline)} s
              {" · "}{Math.round(100 * availability)}% renewable availability at start
            </p>
          </div>
        );
      })}
      <div className="replay-legend" aria-hidden="true">
        <span><i className="replay-wait" />Queued</span>
        <span><i className="replay-run" />Running</span>
        <span><i className="replay-event replay-arrival" />Arrival</span>
        <span><i className="replay-event replay-start" />Start</span>
        <span><i className="replay-event replay-finish" />Finish</span>
        <span><i className="replay-deadline" />Deadline</span>
      </div>
    </section>
  );
}

function SavedReplay() {
  const [scenario, setScenario] = useState("low_load");
  const [jobs, setJobs] = useState(10);
  const [servers, setServers] = useState(5);
  const [seed, setSeed] = useState(42);
  const [modelSeed, setModelSeed] = useState(42);
  const [replay, setReplay] = useState(null);
  const [jobId, setJobId] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function runReplay(event) {
    event.preventDefault();
    setLoading(true);
    setError("");
    setReplay(null);
    try {
      const response = scenario === "custom"
        ? await fetch(`${API_URL}/compare`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            jobs: Number(jobs), servers: Number(servers), seed: Number(seed), model_seed: modelSeed,
          }),
        })
        : await fetch(`${API_URL}/replays/${scenario}?model_seed=${modelSeed}`);
      if (!response.ok) {
        throw new Error("The replay request failed.");
      }
      const data = await response.json();
      const deferred = new Map(data.policies.renewable_edf.completion_records.map((record) => [record.job_id, record]));
      const baseline = data.policies.edf.completion_records;
      const example = baseline.find((record) => {
        const other = deferred.get(record.job_id);
        if (!other) return false;
        return scenario === "high_load"
          ? !record.deadline_violated && other.deadline_violated
          : other.start_time > record.start_time && !other.deadline_violated;
      }) ?? baseline[0];
      setJobId(example?.job_id ?? null);
      setReplay(data);
    } catch {
      setError("Could not run the comparison. Check that the GreenSched API is running.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="simulation-card saved-replay" aria-labelledby="saved-replay-title">
      <h3 id="saved-replay-title">Live comparison</h3>
      <form className="replay-controls" onSubmit={runReplay}>
        <label className="form-group">
          Scenario
          <select
            value={scenario}
            disabled={loading}
            onChange={(event) => {
              setScenario(event.target.value);
              setReplay(null);
              setError("");
            }}
          >
            {SCENARIOS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
        {scenario === "custom" && (
          <>
            <label className="form-group">
              Jobs
              <input type="number" min="1" required value={jobs} disabled={loading} onChange={(event) => setJobs(event.target.value)} />
            </label>
            <label className="form-group">
              Servers
              <input type="number" min="1" required value={servers} disabled={loading} onChange={(event) => setServers(event.target.value)} />
            </label>
            <label className="form-group">
              Workload seed
              <input type="number" required value={seed} disabled={loading} onChange={(event) => setSeed(event.target.value)} />
            </label>
          </>
        )}
        <label className="form-group">
          Model training seed
          <select value={modelSeed} disabled={loading} onChange={(event) => setModelSeed(Number(event.target.value))}>
            {[42, 43, 44].map((seed) => <option key={seed} value={seed}>{seed}</option>)}
          </select>
        </label>
        <button className="run-button comparison-run-button" type="submit" disabled={loading}>
          {loading ? "Running…" : "Run comparison"}
        </button>
      </form>
      {scenario === "custom" && <p>PPO and DQN checkpoints require five servers.</p>}
      {error && <p className="error-message" role="alert">{error}</p>}
      {replay && (
        <p className="replay-config" role="status">
          Workload seed {replay.config.seed} · Model seed {replay.config.model_seed} · {replay.config.jobs} jobs · {replay.config.servers} servers · {replay.config.horizon} simulated seconds
        </p>
      )}
      <PolicyMetrics replay={replay} />
      {replay?.renewable_availability && jobId !== null && (
        <JobTimeline replay={replay} jobId={jobId} setJobId={setJobId} />
      )}
    </section>
  );
}

export default SavedReplay;
