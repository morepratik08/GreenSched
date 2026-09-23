function RenewableChart() {
  const points = [
    [0, 70],
    [12, 76],
    [24, 82],
    [36, 74],
    [48, 88],
    [60, 79],
    [72, 91],
    [84, 68],
    [100, 62],
  ];

  const path = points
    .map(([x, y], index) => {
      const chartY = 100 - y;
      return `${index === 0 ? "M" : "L"} ${x} ${chartY}`;
    })
    .join(" ");

  return (
    <div className="chart-card">

      <div className="chart-header">

        <div>
          <h3>Renewable Energy</h3>
          <p>Renewable availability over simulation time</p>
        </div>

        <div className="renewable-badge">
          68% Available
        </div>

      </div>

      <div className="line-chart">

        <div className="chart-y-labels">
          <span>100%</span>
          <span>75%</span>
          <span>50%</span>
          <span>25%</span>
          <span>0%</span>
        </div>

        <svg
          viewBox="0 0 100 100"
          preserveAspectRatio="none"
          className="line-svg"
        >

          <defs>
            <linearGradient
              id="areaGradient"
              x1="0"
              y1="0"
              x2="0"
              y2="1"
            >
              <stop
                offset="0%"
                stopColor="rgba(34,197,94,0.25)"
              />

              <stop
                offset="100%"
                stopColor="rgba(34,197,94,0)"
              />
            </linearGradient>
          </defs>

          <path
            d={`${path} L 100 100 L 0 100 Z`}
            fill="url(#areaGradient)"
          />

          <path
            d={path}
            fill="none"
            stroke="#22c55e"
            strokeWidth="2"
            vectorEffect="non-scaling-stroke"
          />

        </svg>

      </div>

      <div className="chart-x-labels">
        <span>0</span>
        <span>20</span>
        <span>40</span>
        <span>60</span>
        <span>80</span>
        <span>100</span>
      </div>

    </div>
  );
}

export default RenewableChart;