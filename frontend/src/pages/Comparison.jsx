import { useState } from "react";
import ComparisonChart from "../charts/ComparisonChart";

function Comparison() {
  const [jobs, setJobs] = useState(10);
  const [servers, setServers] = useState(4);
  const [seed, setSeed] = useState(42);

  const [results, setResults] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const runComparison = async () => {
    setLoading(true);
    setError("");
    setResults(null);

    try {
      const commonConfig = {
        jobs: Number(jobs),
        servers: Number(servers),
        seed: Number(seed),
      };

      const [roundRobinResponse, greedyResponse] = await Promise.all([
        fetch("http://127.0.0.1:8000/simulate", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            scheduler: "round_robin",
            ...commonConfig,
          }),
        }),

        fetch("http://127.0.0.1:8000/simulate", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            scheduler: "greedy",
            ...commonConfig,
          }),
        }),
      ]);

      if (!roundRobinResponse.ok || !greedyResponse.ok) {
        throw new Error("Comparison request failed");
      }

      const roundRobin = await roundRobinResponse.json();
      const greedy = await greedyResponse.json();

      setResults({
        roundRobin,
        greedy,
      });
    } catch (err) {
      setError(
        "Could not connect to the GreenSched backend. Make sure FastAPI is running."
      );
    } finally {
      setLoading(false);
    }
  };

  const getRow = (schedulerName, data) => {
    if (!data) {
      return {
        scheduler: schedulerName,
        energy: "—",
        renewable: "—",
        violations: "—",
        throughput: "—",
        utilization: "—",
      };
    }

    const throughput =
      data.simulation_time > 0
        ? data.completed_jobs / data.simulation_time
        : 0;

    return {
      scheduler: schedulerName,
      energy: `${data.total_energy_kwh.toFixed(6)} kWh`,
      renewable: `${(data.renewable_utilization * 100).toFixed(2)}%`,
      violations: data.deadline_violations,
      throughput: `${throughput.toFixed(4)} jobs/s`,
      utilization: `${data.average_cpu_utilization.toFixed(2)}%`,
    };
  };

  const comparisonData = [
    getRow("Round Robin", results?.roundRobin),
    getRow("Greedy Least Loaded", results?.greedy),
    {
      scheduler: "PPO",
      energy: "—",
      renewable: "—",
      violations: "—",
      throughput: "—",
      utilization: "—",
    },
  ];

  return (
    <div>
      <div className="page-heading">
        <div>
          <h2>Scheduler Comparison</h2>

          <p>
            Compare Round Robin, Greedy Least Loaded and PPO
            using common evaluation metrics.
          </p>
        </div>

        <div className="comparison-badge">
          Same Workload
        </div>
      </div>

      <div className="comparison-info">
        <div>
          <strong>Experimental Setup</strong>

          <p>
            Round Robin and Greedy are evaluated using the same
            workload, number of servers, random seed, renewable
            energy model and energy model.
          </p>
        </div>
      </div>

      {/* Comparison Configuration */}

      <div className="simulation-card comparison-config-card">

        <h3>Comparison Configuration</h3>

        <div className="comparison-form">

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
            className="run-button comparison-run-button"
            onClick={runComparison}
            disabled={loading}
          >
            {loading ? "Running Comparison..." : "Run Comparison"}
          </button>

        </div>

        {error && (
          <div className="error-message">
            {error}
          </div>
        )}

      </div>

      {/* Chart */}

      <ComparisonChart />

      {/* Results */}

      <div className="comparison-table-wrapper">

        <div className="section-heading">

          <div>
            <h3>Evaluation Metrics</h3>

            <p>
              {results
                ? "Results generated from the GreenSched simulation backend."
                : "Run the comparison to generate actual evaluation values."}
            </p>
          </div>

        </div>

        <div className="table-container">

          <table>

            <thead>

              <tr>
                <th>Scheduler</th>
                <th>Energy</th>
                <th>Renewable</th>
                <th>Deadline Violations</th>
                <th>Throughput</th>
                <th>Server Utilization</th>
              </tr>

            </thead>

            <tbody>

              {comparisonData.map((row) => (
                <tr key={row.scheduler}>

                  <td>
                    <strong>
                      {row.scheduler}
                    </strong>
                  </td>

                  <td>{row.energy}</td>
                  <td>{row.renewable}</td>
                  <td>{row.violations}</td>
                  <td>{row.throughput}</td>
                  <td>{row.utilization}</td>

                </tr>
              ))}

            </tbody>

          </table>

        </div>

      </div>

    </div>
  );
}

export default Comparison;