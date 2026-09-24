import { useState } from "react";

function Simulation() {
  const [scheduler, setScheduler] = useState("round_robin");
  const [jobs, setJobs] = useState(10);
  const [servers, setServers] = useState(4);
  const [seed, setSeed] = useState(42);

  const [results, setResults] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const runSimulation = async () => {
    setLoading(true);
    setError("");
    setResults(null);

    try {
      const response = await fetch("http://127.0.0.1:8000/simulate", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          scheduler,
          jobs: Number(jobs),
          servers: Number(servers),
          seed: Number(seed),
        }),
      });

      if (!response.ok) {
        throw new Error("Simulation request failed");
      }

      const data = await response.json();

      setResults(data);

      localStorage.setItem(
  "greensched_latest_results",
  JSON.stringify(data)
);

    } catch (err) {
      setError(
        "Could not connect to the GreenSched backend. Make sure FastAPI is running."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h2>Simulation</h2>
          <p>Run GreenSched using the actual Python simulation backend.</p>
        </div>
      </div>

      <div className="simulation-layout">
        {/* Simulation Controls */}
        <div className="simulation-card">
          <h3>Simulation Configuration</h3>

          <div className="form-group">
            <label>Scheduler</label>

            <select
              value={scheduler}
              onChange={(e) => setScheduler(e.target.value)}
            >
              <option value="round_robin">Round Robin</option>
              <option value="greedy">Greedy</option>
            </select>
          </div>

          <div className="form-group">
            <label>Number of Jobs</label>

            <input
              type="number"
              min="1"
              value={jobs}
              onChange={(e) => setJobs(e.target.value)}
            />
          </div>

          <div className="form-group">
            <label>Number of Servers</label>

            <input
              type="number"
              min="1"
              value={servers}
              onChange={(e) => setServers(e.target.value)}
            />
          </div>

          <div className="form-group">
            <label>Random Seed</label>

            <input
              type="number"
              value={seed}
              onChange={(e) => setSeed(e.target.value)}
            />
          </div>

          <button
            className="run-button"
            onClick={runSimulation}
            disabled={loading}
          >
            {loading ? "Running Simulation..." : "Run Simulation"}
          </button>

          {error && <div className="error-message">{error}</div>}
        </div>

        {/* Results */}
        <div className="simulation-card">
          <h3>Simulation Results</h3>

          {!results && !loading && (
            <div className="empty-state">
              Configure the simulation and click{" "}
              <strong>Run Simulation</strong>.
            </div>
          )}

          {loading && (
            <div className="empty-state">
              Running GreenSched simulation...
            </div>
          )}

          {results && (
            <div className="results-grid">
              <div className="result-item">
                <span>Scheduler</span>
                <strong>
                  {results.scheduler === "round_robin"
                    ? "Round Robin"
                    : "Greedy"}
                </strong>
              </div>

              <div className="result-item">
                <span>Completed Jobs</span>
                <strong>
                  {results.completed_jobs}/{results.total_jobs}
                </strong>
              </div>

              <div className="result-item">
                <span>Deadline Violations</span>
                <strong>{results.deadline_violations}</strong>
              </div>

              <div className="result-item">
                <span>Total Energy</span>
                <strong>
                  {results.total_energy_kwh.toFixed(6)} kWh
                </strong>
              </div>

              <div className="result-item">
                <span>Renewable Energy</span>
                <strong>
                  {results.renewable_energy_kwh.toFixed(6)} kWh
                </strong>
              </div>

              <div className="result-item">
                <span>Grid Energy</span>
                <strong>
                  {results.grid_energy_kwh.toFixed(6)} kWh
                </strong>
              </div>

              <div className="result-item">
                <span>Simulation Time</span>
                <strong>{results.simulation_time} s</strong>
              </div>

              <div className="result-item">
                <span>Rejected Jobs</span>
                <strong>{results.rejected_jobs}</strong>
              </div>

              <div className="result-item">
                <span>Renewable Utilization</span>
                <strong>
                  {(results.renewable_utilization * 100).toFixed(2)}%
                </strong>
              </div>

              <div className="result-item">
                <span>Average CPU Utilization</span>
                <strong>
                  {results.average_cpu_utilization.toFixed(2)}%
                </strong>
              </div>

              <div className="result-item">
                <span>Average Memory Utilization</span>
                <strong>
                  {results.average_memory_utilization.toFixed(2)}%
                </strong>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default Simulation;