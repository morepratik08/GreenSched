function ServerUtilizationChart() {
  const servers = [
    { id: "S1", value: 72 },
    { id: "S2", value: 48 },
    { id: "S3", value: 91 },
    { id: "S4", value: 64 },
    { id: "S5", value: 57 },
    { id: "S6", value: 38 },
  ];

  return (
    <div className="chart-card">

      <div className="chart-header">
        <div>
          <h3>Server Utilization</h3>
          <p>Current CPU utilization across servers</p>
        </div>

        <span className="chart-period">
          Live
        </span>
      </div>

      <div className="bar-chart">

        {servers.map((server) => (
          <div className="bar-column" key={server.id}>

            <div className="bar-value">
              {server.value}%
            </div>

            <div className="bar-background">

              <div
                className="bar-fill"
                style={{
                  height: `${server.value}%`,
                }}
              ></div>

            </div>

            <div className="bar-label">
              {server.id}
            </div>

          </div>
        ))}

      </div>

    </div>
  );
}

export default ServerUtilizationChart;