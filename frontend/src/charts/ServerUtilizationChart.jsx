export default function ServerUtilizationChart({ servers }) {
  return (
    <section className="chart-card">
      <div className="chart-header"><div><h3>Server utilization</h3><p>Average CPU use over the simulation horizon</p></div></div>
      <div className="bar-chart">
        {Object.entries(servers).map(([id, metrics]) => (
          <div className="bar-column" key={id}>
            <div className="bar-value">{metrics.cpu_utilization.toFixed(1)}%</div>
            <div className="bar-background"><div className="bar-fill" style={{ height: metrics.cpu_utilization + "%" }} /></div>
            <div className="bar-label">S{id}</div>
          </div>
        ))}
      </div>
    </section>
  );
}
