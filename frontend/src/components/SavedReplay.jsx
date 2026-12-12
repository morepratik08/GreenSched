import { useState } from "react";
import { API_URL, POLICY_NAMES, readApiResponse } from "../comparisonPolicies";
import { initialWorkload, workloadPayload } from "../workloadConfig";
import WorkloadFields from "./WorkloadFields";
import "./SavedReplay.css";

const scenarios = [
  ["low_load", "Low load · tight deadlines"],
  ["high_load", "High load · tight deadlines"],
  ["custom", "Custom workload"],
];

const timeLabel = (value) => value == null ? "—" : value.toLocaleString(undefined, { maximumFractionDigits: 2 }) + " s";

function PolicyMetrics({ replay }) {
  if (!replay) return null;
  return (
    <div className="table-container">
      <table aria-label="Live comparison results">
        <thead><tr>
          <th scope="col">Scheduler</th><th scope="col">Completed / requested</th><th scope="col">On time</th>
          <th scope="col">Deadline misses</th><th scope="col">Unresolved</th><th scope="col">Rejected</th>
          <th scope="col">Grid Wh / completed job</th><th scope="col">Total Wh</th>
          <th scope="col">Renewable share</th><th scope="col">Active jobs/s</th>
        </tr></thead>
        <tbody>
          {Object.entries(POLICY_NAMES).map(([key, label]) => {
            const data = replay.policies[key];
            const grid = data?.completed_jobs ? (1000 * data.grid_energy_kwh / data.completed_jobs).toFixed(4) : "—";
            return (
              <tr key={key}>
                <th scope="row">{label}</th>
                {data ? (
                  <>
                    <td>{data.completed_jobs} / {data.requested_jobs}</td>
                    <td>{data.on_time_jobs} ({(100 * data.requested_on_time_rate).toFixed(2)}%)</td>
                    <td>{data.deadline_violations}</td><td>{data.unresolved_jobs}</td><td>{data.rejected_jobs}</td>
                    <td>{grid}</td><td>{(1000 * data.total_energy_kwh).toFixed(3)}</td>
                    <td>{(100 * data.renewable_utilization).toFixed(1)}%</td>
                    <td>{data.active_throughput_jobs_per_s?.toFixed(3) ?? "—"}</td>
                  </>
                ) : <td colSpan={9}>{replay.unavailable[key] ?? "—"}</td>}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function JobTimeline({ replay, jobId, setJobId }) {
  const [policy, setPolicy] = useState("renewable_edf");
  const baseline = replay.policies.edf.job_records;
  const immediate = baseline.find((record) => record.job_id === jobId);
  const other = replay.policies[policy].job_records.find((record) => record.job_id === jobId);
  const horizon = replay.config.horizon;
  const { arrival_time: arrival, absolute_deadline: deadline } = immediate;
  const from = Math.max(0, Math.floor(Math.min(arrival, horizon)) - 2);
  const to = Math.min(horizon, Math.ceil(Math.max(
    deadline, immediate.completion_time ?? 0, other.completion_time ?? 0,
    immediate.status === "running" || other.status === "running" ? horizon : 0,
  )) + 2);
  const offset = (seconds) => 100 * (seconds - from) / Math.max(to - from, 0.001);
  const visible = (seconds) => seconds != null && seconds >= from && seconds <= to;
  const split = Math.max(1, Math.ceil((to - from) / 140));
  const samples = replay.renewable_availability.slice(from, Math.ceil(to));
  const lefts = Array.from({ length: Math.ceil(samples.length / split) }, (_, index) => {
    const block = samples.slice(index * split, (index + 1) * split);
    return block.reduce((a, b) => a + b, 0) / block.length;
  });

  return (
    <section className="replay-timeline" aria-labelledby="replay-timeline-title">
      <div className="replay-controls">
        <h4 id="replay-timeline-title">Job timeline</h4>
        <label className="form-group">
          Job
          <select value={jobId} onChange={(event) => setJobId(Number(event.target.value))}>
            {baseline.map((row) => <option key={row.job_id} value={row.job_id}>Job {row.job_id}</option>)}
          </select>
        </label>
        <label className="form-group">
          Compare with immediate EDF
          <select value={policy} onChange={(event) => setPolicy(event.target.value)}>
            {Object.keys(replay.policies).filter((key) => key !== "edf").map((key) => (
              <option key={key} value={key}>{POLICY_NAMES[key]}</option>
            ))}
          </select>
        </label>
      </div>
      <div className="replay-track-label"><strong>Renewable availability</strong><span>0–100%</span></div>
      <div className="replay-profile" aria-hidden="true">
        {lefts.map((fraction, index) => <span key={index} style={{ height: 100 * fraction + "%" }} />)}
      </div>
      <div className="replay-axis"><span>{timeLabel(from)}</span><span>{timeLabel(to)}</span></div>
      {[["edf", immediate], [policy, other]].map(([key, record]) => {
        const { start_time: start, completion_time: finish, status } = record;
        const runEnd = status === "running" ? horizon : finish;
        const waitEnd = status === "queued" ? horizon : start;
        const availability = start == null ? null : replay.renewable_availability[Math.floor(start)];
        const markers = [[arrival, "arrival"], [start, "start"], [finish, "finish"]];
        const label = status === "completed" ? (record.deadline_violated ? "Completed late" : "Completed on time") : status;
        return (
          <div className="replay-lane" key={key}>
            <div className="replay-track-label">
              <strong>{POLICY_NAMES[key]}</strong>
              <span className={record.deadline_violated ? "replay-late-label" : ""}>{label}</span>
            </div>
            <div className="replay-track" aria-hidden="true">
              {visible(arrival) && visible(waitEnd) && <span className="replay-wait"
                style={{ left: offset(arrival) + "%", width: (offset(waitEnd) - offset(arrival)) + "%" }} />}
              {visible(start) && visible(runEnd) && <span className="replay-run"
                style={{ left: offset(start) + "%", width: (offset(runEnd) - offset(start)) + "%" }} />}
              {visible(deadline) && <span className="replay-deadline" style={{ left: offset(deadline) + "%" }} />}
              {markers.filter(([time]) => visible(time)).map(([time, event]) => (
                <span key={event} className={"replay-event replay-" + event} style={{ left: offset(time) + "%" }} />
              ))}
            </div>
            <p>
              Arrival {timeLabel(arrival)} · Start {timeLabel(start)} · Finish {timeLabel(finish)} · Deadline {timeLabel(deadline)}
              {availability != null && " · " + Math.round(100 * availability) + "% renewable at start"}
              {record.deadline_violated && status !== "completed" && " · deadline missed"}
            </p>
          </div>
        );
      })}
    </section>
  );
}

export default function SavedReplay() {
  const [scenario, setScenario] = useState("low_load");
  const [draft, setDraft] = useState(() => initialWorkload(5));
  const [modelSeed, setModelSeed] = useState(42);
  const [replay, setReplay] = useState(null);
  const [jobId, setJobId] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const custom = scenario === "custom";
  const useArchivedModels = !custom || (draft.servers === 5 && !draft.hardware_runtime && draft.dispatch_mode === "single"
    && draft.renewable_capacity_kw === "" && draft.idle_power_kw === 0.1 && draft.max_power_kw === 0.5 && draft.facility_multiplier === 1);

  async function runReplay(event) {
    event.preventDefault();
    setLoading(true);
    setError("");
    setReplay(null);
    try {
      const signal = AbortSignal.timeout(35000);
      const response = custom
        ? await fetch(API_URL + "/compare", {
          method: "POST", headers: { "Content-Type": "application/json" }, signal,
          body: JSON.stringify({ ...workloadPayload(draft), model_seed: modelSeed }),
        })
        : await fetch(API_URL + "/replays/" + scenario + "?model_seed=" + modelSeed, { signal });
      const data = await readApiResponse(response);
      const deferred = new Map(data.policies.renewable_edf.job_records.map((row) => [row.job_id, row]));
      const baseline = data.policies.edf.job_records;
      const example = baseline.find((row) => {
        const other = deferred.get(row.job_id);
        return other?.status === "completed" && row.status === "completed" && (
          scenario === "high_load" ? !row.deadline_violated && other.deadline_violated
            : other.start_time > row.start_time && !other.deadline_violated
        );
      }) ?? baseline[0];
      setJobId(example?.job_id ?? null);
      setReplay(data);
    } catch (error) {
      setError(error.name === "TimeoutError" ? "The comparison request timed out." : error.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="simulation-card saved-replay" aria-labelledby="saved-replay-title">
      <h3 id="saved-replay-title">Run comparison</h3>
      <form onSubmit={runReplay}>
        <fieldset disabled={loading}>
          <div className="replay-controls">
            <label className="form-group">
              Scenario
              <select value={scenario} onChange={(event) => {
                setScenario(event.target.value);
                setReplay(null);
                setError("");
              }}>
                {scenarios.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select>
            </label>
            {useArchivedModels && <label className="form-group">
              Model training seed
              <select value={modelSeed} onChange={(event) => setModelSeed(Number(event.target.value))}>
                {[42, 43, 44].map((seed) => <option key={seed} value={seed}>{seed}</option>)}
              </select>
            </label>}
          </div>
          {custom && <WorkloadFields draft={draft} setDraft={setDraft} />}
          <button className="run-button comparison-run-button" type="submit">{loading ? "Running…" : "Run comparison"}</button>
        </fieldset>
      </form>
      {custom && !useArchivedModels && <p>Archived PPO and DQN checkpoints require five servers, fixed runtime, single dispatch, and default power settings.</p>}
      {error && <p className="error-message" role="alert">{error}</p>}
      {replay && (
        <p className="replay-config" role="status">
          Workload seed {replay.config.seed} · {replay.config.jobs} jobs · {replay.config.servers} servers · {timeLabel(replay.config.horizon)}
          {" · "}{replay.config.dispatch_mode} dispatch · {replay.config.hardware_runtime ? "simulated hardware" : "fixed runtime"}
        </p>
      )}
      <PolicyMetrics replay={replay} />
      {replay && jobId !== null && <JobTimeline replay={replay} jobId={jobId} setJobId={setJobId} />}
    </section>
  );
}
