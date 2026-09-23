function ComparisonChart() {
  const data = [
    {
      name: "Energy",
      rr: 78,
      greedy: 69,
      ppo: 58,
    },
    {
      name: "Renewable",
      rr: 52,
      greedy: 64,
      ppo: 76,
    },
    {
      name: "Throughput",
      rr: 61,
      greedy: 70,
      ppo: 82,
    },
  ];

  return (
    <div className="chart-card">

      <div className="chart-header">

        <div>
          <h3>Scheduler Comparison</h3>
          <p>Normalized comparison of scheduling metrics</p>
        </div>

        <div className="legend">

          <span>
            <i className="legend-dot rr"></i>
            RR
          </span>

          <span>
            <i className="legend-dot greedy"></i>
            Greedy
          </span>

          <span>
            <i className="legend-dot ppo"></i>
            PPO
          </span>

        </div>

      </div>

      <div className="comparison-chart">

        {data.map((item) => (
          <div className="comparison-row" key={item.name}>

            <div className="comparison-label">
              {item.name}
            </div>

            <div className="comparison-bars">

              <div
                className="comparison-bar rr"
                style={{ width: `${item.rr}%` }}
              >
                <span>{item.rr}</span>
              </div>

              <div
                className="comparison-bar greedy"
                style={{ width: `${item.greedy}%` }}
              >
                <span>{item.greedy}</span>
              </div>

              <div
                className="comparison-bar ppo"
                style={{ width: `${item.ppo}%` }}
              >
                <span>{item.ppo}</span>
              </div>

            </div>

          </div>
        ))}

      </div>

    </div>
  );
}

export default ComparisonChart;