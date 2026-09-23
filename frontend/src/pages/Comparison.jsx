
import ComparisonChart from "../charts/ComparisonChart";

function Comparison() {
  const comparisonData = [
    {
      scheduler: "Round Robin",
      energy: "—",
      renewable: "—",
      violations: "—",
      throughput: "—",
      utilization: "—",
    },
    {
      scheduler: "Greedy Least Loaded",
      energy: "—",
      renewable: "—",
      violations: "—",
      throughput: "—",
      utilization: "—",
    },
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
            All schedulers should use the same workload,
            seed, renewable-energy scenario, energy model
            and evaluation period.
          </p>
        </div>

      </div>

      <ComparisonChart />

      <div className="comparison-table-wrapper">

        <div className="section-heading">

          <div>
            <h3>Evaluation Metrics</h3>

            <p>
              Actual values will appear after connecting
              the Python evaluation pipeline.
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