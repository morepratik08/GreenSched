import StatCard from "../components/StatCard";
import ServerUtilizationChart from "../charts/ServerUtilizationChart";
import RenewableChart from "../charts/RenewableChart";
import JobTable from "../components/JobTable";
import { POLICY_NAMES } from "../comparisonPolicies";

export default function Dashboard({ results, onJobs }) {
  if (!results) return <p>Run a simulation to see job, server, and energy results here.</p>;
  return (
    <div>
      <div className="page-heading"><div>
        <h2>Latest simulation</h2>
        <p>{POLICY_NAMES[results.scheduler]} · seed {results.seed} · {results.servers} servers · {results.dispatch_mode} dispatch</p>
      </div></div>
      {results.previous_format && <p>Earlier saved run. Per-job details and renewable samples are limited.</p>}
      <div className="stats-grid">
        <StatCard title="Completed jobs" value={results.completed_jobs} unit={" / " + results.requested_jobs}
          description={results.on_time_jobs + " on time · " + results.unresolved_jobs + " unresolved"} icon="◉" type="blue" />
        <StatCard title="Simulation horizon" value={results.simulation_time.toFixed(2)} unit=" s"
          description={results.active_seconds == null ? "Active time unavailable" : results.active_seconds.toFixed(2) + " s with running jobs"}
          icon="◷" type="blue" />
        <StatCard title="Grid electricity" value={results.grid_energy_kwh.toFixed(5)} unit=" kWh"
          description={results.total_energy_kwh.toFixed(5) + " kWh modeled server electricity"} icon="⚡" type="yellow" />
        <StatCard title="Renewable share" value={(100 * results.renewable_utilization).toFixed(1)} unit="%"
          description={results.deadline_violations + " deadline violations"} icon="♻" type="green" />
      </div>
      <div className="charts-grid">
        <ServerUtilizationChart servers={results.server_utilizations} />
        {results.renewable_availability.length > 0 && <RenewableChart samples={results.renewable_availability} horizon={results.horizon} />}
      </div>
      <div className="section-header">
        <h2>Jobs in this run</h2>
        <button className="secondary-button" type="button" onClick={onJobs}>View all jobs →</button>
      </div>
      <JobTable jobs={results.job_records.slice(0, 8)} />
    </div>
  );
}
