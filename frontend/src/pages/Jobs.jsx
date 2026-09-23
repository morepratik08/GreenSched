import JobTable from "../components/JobTable";

function Jobs() {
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
    {
      id: "J105",
      type: "ML",
      cpu: 65,
      memory: 8,
      server: 7,
      status: "Running",
    },
    {
      id: "J106",
      type: "Batch",
      cpu: 35,
      memory: 4,
      server: 4,
      status: "Completed",
    },
    {
      id: "J107",
      type: "Web",
      cpu: 20,
      memory: 2,
      server: 8,
      status: "Completed",
    },
    {
      id: "J108",
      type: "Analytics",
      cpu: 50,
      memory: 6,
      server: 6,
      status: "Waiting",
    },
  ];

  return (
    <div>

      <div className="page-heading">

        <div>
          <h2>Job Activity</h2>
          <p>
            Track workload assignments and execution state.
          </p>
        </div>

        <div className="job-count">
          8 Jobs
        </div>

      </div>

      <div className="job-summary-grid">

        <div className="mini-card">
          <span>Running</span>
          <strong>3</strong>
        </div>

        <div className="mini-card">
          <span>Completed</span>
          <strong>3</strong>
        </div>

        <div className="mini-card">
          <span>Waiting</span>
          <strong>2</strong>
        </div>

        <div className="mini-card">
          <span>Deadline Violations</span>
          <strong>0</strong>
        </div>

      </div>

      <JobTable jobs={jobs} />

    </div>
  );
}

export default Jobs;