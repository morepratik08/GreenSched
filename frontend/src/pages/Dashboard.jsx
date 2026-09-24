import { useEffect, useState } from "react";
import StatCard from "../components/StatCard";
import ServerUtilizationChart from "../charts/ServerUtilizationChart";
import RenewableChart from "../charts/RenewableChart";
import JobTable from "../components/JobTable";

function Dashboard() {
  const [results, setResults] = useState(null);

  useEffect(() => {
    const savedResults = localStorage.getItem(
      "greensched_latest_results"
    );

    if (savedResults) {
      setResults(JSON.parse(savedResults));
    }
  }, []);

  const jobs = [
    {
      id: "J101",
      type: "ML",
      cpu: 70,
      memory: 8,
      server: 3,
      status: "Running",
    },
    {
      id: "J102",
      type: "Batch",
      cpu: 40,
      memory: 4,
      server: 5,
      status: "Completed",
    },
    {
      id: "J103",
      type: "Web",
      cpu: 25,
      memory: 2,
      server: 1,
      status: "Running",
    },
    {
      id: "J104",
      type: "Analytics",
      cpu: 55,
      memory: 6,
      server: 2,
      status: "Waiting",
    },
  ];

  const completedJobs = results?.completed_jobs ?? "—";
  const totalJobs = results?.total_jobs ?? "—";
  const totalEnergy = results
    ? results.total_energy_kwh.toFixed(4)
    : "—";
  const renewableUtilization = results
    ? (results.renewable_utilization * 100).toFixed(1)
    : "—";

  return (
    <div>

      <div className="page-heading">
        <div>
          <h2>Data Center Overview</h2>
          <p>
            Monitor GreenSched simulation activity and energy performance.
          </p>
        </div>

        <div className="live-indicator">
          <span></span>
          {results ? "Simulation Results Available" : "Simulation Ready"}
        </div>
      </div>

      <div className="stats-grid">

        <StatCard
          title="Completed Jobs"
          value={completedJobs}
          unit={results ? `/ ${totalJobs}` : ""}
          description={
            results
              ? `${results.deadline_violations} deadline violations`
              : "Run a simulation to see results"
          }
          icon="◉"
          type="blue"
        />

        <StatCard
          title="Simulation Time"
          value={results ? results.simulation_time : "—"}
          unit={results ? " s" : ""}
          description="Current simulation execution time"
          icon="◷"
          type="blue"
        />

        <StatCard
          title="Energy Consumption"
          value={totalEnergy}
          unit={results ? " kWh" : ""}
          description="Total simulation energy consumption"
          icon="⚡"
          type="yellow"
        />

        <StatCard
          title="Renewable Utilization"
          value={renewableUtilization}
          unit={results ? "%" : ""}
          description="Energy supplied by renewable sources"
          icon="♻"
          type="green"
        />

      </div>

      <div className="dashboard-grid">

        <ServerUtilizationChart />

        <RenewableChart />

      </div>

      <div className="section-heading">
        <div>
          <h3>Recent Job Activity</h3>
          <p>
            Latest workload assignments in the simulation.
          </p>
        </div>

        <button className="secondary-button">
          View All Jobs →
        </button>
      </div>

      <JobTable jobs={jobs} />

    </div>
  );
}

export default Dashboard;