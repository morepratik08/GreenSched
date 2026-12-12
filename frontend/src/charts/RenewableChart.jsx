export default function RenewableChart({ samples, horizon }) {
  const groupSize = Math.max(1, Math.ceil(samples.length / 90));
  const averages = Array.from({ length: Math.ceil(samples.length / groupSize) }, (_, index) => {
    const group = samples.slice(index * groupSize, (index + 1) * groupSize);
    return group.reduce((sum, value) => sum + value, 0) / group.length;
  });
  return (
    <section className="chart-card">
      <div className="chart-header"><div><h3>Renewable availability</h3><p>Modeled electricity share over the run</p></div></div>
      <div className="replay-profile" role="img" aria-label={"Renewable availability over " + horizon.toFixed(2) + " simulated seconds"}>
        {averages.map((fraction, index) => <span key={index} style={{ height: 100 * fraction + "%" }}
          title={index * groupSize + " s · " + (100 * fraction).toFixed(1) + "% renewable"} />)}
      </div>
      <div className="replay-axis"><span>0 s</span><span>{horizon.toFixed(2)} s</span></div>
    </section>
  );
}
