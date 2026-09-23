function JobTable({ jobs = [] }) {
  return (
    <div className="table-container">

      <table>

        <thead>
          <tr>
            <th>Job ID</th>
            <th>Type</th>
            <th>CPU</th>
            <th>Memory</th>
            <th>Server</th>
            <th>Status</th>
          </tr>
        </thead>

        <tbody>

          {jobs.map((job) => (
            <tr key={job.id}>

              <td>
                <strong>{job.id}</strong>
              </td>

              <td>
                <span className="job-type">
                  {job.type}
                </span>
              </td>

              <td>{job.cpu}%</td>

              <td>{job.memory} GB</td>

              <td>
                Server {job.server}
              </td>

              <td>
                <span
                  className={`job-status ${job.status.toLowerCase()}`}
                >
                  {job.status}
                </span>
              </td>

            </tr>
          ))}

        </tbody>

      </table>

    </div>
  );
}

export default JobTable;