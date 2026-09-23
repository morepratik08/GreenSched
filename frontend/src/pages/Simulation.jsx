import { useState } from "react";

function Simulation() {
  const [scheduler, setScheduler] = useState("Round Robin");
  const [jobs, setJobs] = useState(50);
  const [seed, setSeed] = useState(42);
  const [running, setRunning] = useState(false);

  const runSimulation = () => {
    setRunning(true);

    setTimeout(() => {
      setRunning(false);
    }, 1500);
  };

  return (
    <div>

      <div className="page-heading">
        <div>
          <h2>Run Simulation</h2>
          <p>
            Configure a workload and execute the GreenSched simulator.
          </p>
        </div>
      </div>

      <div className="simulation-layout">

        <div className="form-card">

          <div className="card-title">
            <h3>Simulation Configuration</h3>
            <p>
              Configure the scheduling experiment.
            </p>
          </div>

          <div className="form-group">

            <label>
              Scheduler
            </label>

            <select
              value={scheduler}
              onChange={(e) =>
                setScheduler(e.target.value)
              }
            >
              <option>Round Robin</option>
              <option>Greedy Least Loaded</option>
              <option>PPO</option>
            </select>

          </div>

          <div className="form-group">

            <label>
              Number of Jobs
            </label>

            <input
              type="number"
              min="1"
              value={jobs}
              onChange={(e) =>
                setJobs(e.target.value)
              }
            />

          </div>

          <div className="form-group">

            <label>
              Workload Seed
            </label>

            <input
              type="number"
              value={seed}
              onChange={(e) =>
                setSeed(e.target.value)
              }
            />

            <small>
              Same seed produces the same workload.
            </small>

          </div>

          <div className="form-group">

            <label>
              Number of Servers
            </label>

            <input
              type="number"
              value="10"
              readOnly
            />

          </div>

          <button
            className="primary-button simulation-button"
            onClick={runSimulation}
            disabled={running}
          >
            {running
              ? "Running Simulation..."
              : "▶  Run Simulation"}
          </button>

        </div>

        <div className="result-card">

          <div className="card-title">
            <h3>Simulation Result</h3>
            <p>
              Latest execution summary.
            </p>
          </div>

          <div className="result-grid">

            <div className="result-item">
              <span>Scheduler</span>
              <strong>{scheduler}</strong>
            </div>

            <div className="result-item">
              <span>Jobs</span>
              <strong>{jobs}</strong>
            </div>

            <div className="result-item">
              <span>Workload Seed</span>
              <strong>{seed}</strong>
            </div>

            <div className="result-item">
              <span>Status</span>
              <strong className="success-text">
                Ready
              </strong>
            </div>

          </div>

          <div className="simulation-note">
            <span>ⓘ</span>

            <p>
              Results shown here will later come directly
              from the GreenSched Python simulation engine.
            </p>
          </div>

        </div>

      </div>

    </div>
  );
}

export default Simulation;