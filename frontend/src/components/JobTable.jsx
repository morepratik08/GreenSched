export default function JobTable({ jobs }) {
  if (!jobs.length) return <p>No jobs in this simulation.</p>;
  return (
    <div className="table-container">
      <table aria-label="Simulation jobs">
        <thead><tr>
          <th scope="col">Job</th><th scope="col">Type</th><th scope="col">CPU</th><th scope="col">Memory</th>
          <th scope="col">Server</th><th scope="col">Status</th><th scope="col">Deadline</th>
        </tr></thead>
        <tbody>
          {jobs.map((job) => (
            <tr key={job.job_id}>
              <th scope="row">{job.job_id}</th><td>{job.job_type ?? "—"}</td>
              <td>{job.cpu_required == null ? "—" : job.cpu_required + "%"}</td>
              <td>{job.memory_required == null ? "—" : job.memory_required + " GB"}</td><td>{job.server_id ?? "—"}</td>
              <td><span className={"job-status " + job.status}>{job.status}</span></td>
              <td>{job.deadline_violated ? "Missed" : job.absolute_deadline.toFixed(2) + " s"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
