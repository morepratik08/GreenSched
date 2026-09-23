function ServerCard({
  id,
  cpu,
  memory,
  jobs,
  status,
}) {
  const getLoadClass = (value) => {
    if (value >= 85) return "danger";
    if (value >= 70) return "warning";
    return "normal";
  };

  return (
    <div className="server-card">

      <div className="server-card-header">

        <div className="server-name">
          <div className="server-symbol">
            S
          </div>

          <div>
            <strong>Server {id}</strong>
            <span>Compute Node</span>
          </div>
        </div>

        <span className={`server-status ${status.toLowerCase()}`}>
          {status}
        </span>

      </div>

      <div className="resource-row">

        <div className="resource-label">
          <span>CPU Utilization</span>
          <strong>{cpu}%</strong>
        </div>

        <div className="progress-bar">
          <div
            className={`progress-fill ${getLoadClass(cpu)}`}
            style={{ width: `${cpu}%` }}
          ></div>
        </div>

      </div>

      <div className="resource-row">

        <div className="resource-label">
          <span>Memory Utilization</span>
          <strong>{memory}%</strong>
        </div>

        <div className="progress-bar">
          <div
            className={`progress-fill ${getLoadClass(memory)}`}
            style={{ width: `${memory}%` }}
          ></div>
        </div>

      </div>

      <div className="server-card-footer">
        <span>Running Jobs</span>
        <strong>{jobs}</strong>
      </div>

    </div>
  );
}

export default ServerCard;