import ServerCard from "../components/ServerCard";

export default function Servers({ results }) {
  if (!results) return <p>Run a simulation to view its servers.</p>;
  return (
    <div>
      <div className="page-heading">
        <h2>Servers in the latest simulation</h2>
        <span>Utilization averaged over {results.simulation_time.toFixed(2)} simulated seconds</span>
      </div>
      <div className="server-grid">
        {Object.entries(results.server_utilizations).map(([id, metrics]) => {
          const running = results.job_records.filter(({ status, server_id }) => status === "running" && server_id === Number(id)).length;
          return <ServerCard key={id} id={id} cpu={Number(metrics.cpu_utilization.toFixed(1))}
            memory={Number(metrics.memory_utilization.toFixed(1))} jobs={results.previous_format ? "—" : running}
            status={results.previous_format ? "Recorded" : (running ? "Busy" : "Idle")} />;
        })}
      </div>
    </div>
  );
}
