import JobTable from "../components/JobTable";

export default function Jobs({ results }) {
  if (!results) return <p>Run a simulation to view its jobs.</p>;
  const stats = [
    ["Completed", results.completed_jobs], ["Running", results.running_jobs], ["Queued", results.queued_jobs],
    ["Unreleased", results.unreleased_jobs], ["Rejected", results.rejected_jobs],
  ];
  return (
    <div>
      <div className="page-heading"><h2>Jobs in the latest simulation</h2><span>{results.requested_jobs} requested</span></div>
      <div className="job-summary-grid">
        {stats.map(([label, count]) => <div className="mini-card" key={label}><span>{label}</span><strong>{count}</strong></div>)}
      </div>
      <JobTable jobs={results.job_records} />
    </div>
  );
}
