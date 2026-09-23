import StatCard from "../components/StatCard";
import ServerUtilizationChart from "../charts/ServerUtilizationChart";
import RenewableChart from "../charts/RenewableChart";
import JobTable from "../components/JobTable";

function Dashboard() {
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
          Simulation Ready
        </div>
      </div>

      <div className="stats-grid">

        <StatCard
          title="Active Servers"
          value="8"
          unit="/ 10"
          description="80% of available servers active"
          icon="▦"
          type="green"
        />

        <StatCard
          title="Active Jobs"
          value="24"
          description="Jobs currently being processed"
          icon="◉"
          type="blue"
        />

        <StatCard
          title="Energy Consumption"
          value="12.6"
          unit=" kWh"
          description="Current simulation consumption"
          icon="⚡"
          type="yellow"
        />

        <StatCard
          title="Renewable Utilization"
          value="68"
          unit="%"
          description="Energy supplied by renewables"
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