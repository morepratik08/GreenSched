const advanced = [
  ["Arrival interval (s)", "arrival_interval", 0, 1800], ["Horizon (s)", "horizon", 0.001, 1800],
  ["Deadline offset (s)", "deadline_offset", -7, 1765], ["Flat renewable fraction", "renewable_fraction", 0, 1],
  ["Renewable phase (s)", "renewable_phase", 0, 59.999], ["Renewable threshold", "renewable_threshold", 0, 1],
  ["Urgency margin (s)", "urgency_margin", 0, 1800],
  ["Renewable capacity (kW)", "renewable_capacity_kw", 0, 1000],
  ["Idle power (kW/server)", "idle_power_kw", 0, 10], ["Maximum power (kW/server)", "max_power_kw", 0, 10],
  ["Facility power multiplier", "facility_multiplier", 1, 10],
];
const hardware = [
  ["Cores", "cores", 1, 128], ["Clock (GHz)", "clock_ghz", 0.1, 10],
  ["Operations per cycle", "operations_per_cycle", 0.1, 128],
  ["Cache bandwidth (GB/s)", "cache_bandwidth_gb_s", 0.1, 10000],
  ["Memory bandwidth (GB/s)", "memory_bandwidth_gb_s", 0.1, 10000],
];

function NumberField({ label, name, min, max, step = "any", optional, value, onChange }) {
  return (
    <label className="form-group">
      {label}
      <input name={name} type="number" min={min} max={max} step={step} value={value} required={!optional}
        onChange={({ target }) => onChange(target.value === "" ? "" : target.valueAsNumber)} />
    </label>
  );
}

export default function WorkloadFields({ draft, setDraft, minimumJobs = 1 }) {
  const update = (name, value) => setDraft((previous) => ({ ...previous, [name]: value }));
  return (
    <>
      <div className="replay-controls">
        {[["Jobs", "jobs", minimumJobs, 250], ["Servers", "servers", 1, 32],
          ["Workload seed", "seed", -(2 ** 32), 2 ** 32 - 1]].map(([label, name, min, max]) => (
          <NumberField key={name} {...{ label, name, min, max }} step="1" value={draft[name]}
            onChange={(value) => update(name, value)} />
        ))}
      </div>
      <div className="replay-controls">
        <label className="form-group">
          Dispatch mode
          <select value={draft.dispatch_mode} onChange={(event) => update("dispatch_mode", event.target.value)}>
            <option value="parallel">Fill available capacity each tick</option>
            <option value="single">One start per tick · archived benchmark</option>
          </select>
        </label>
        <label className="form-group">
          Execution model
          <select value={draft.hardware_runtime ? "hardware" : "fixed"}
            onChange={(event) => update("hardware_runtime", event.target.value === "hardware")}>
            <option value="fixed">Fixed processing rate</option>
            <option value="hardware">Simulated hardware with runtime estimates</option>
          </select>
        </label>
      </div>
      <details>
        <summary>Workload and renewable settings</summary>
        <div className="replay-controls">
          {advanced.map(([label, name, min, max]) => (
            <NumberField key={name} {...{ label, name, min, max }} value={draft[name]}
              optional={["horizon", "renewable_fraction", "renewable_capacity_kw"].includes(name)}
              onChange={(value) => update(name, value)} />
          ))}
        </div>
      </details>
      {draft.hardware_runtime && (
        <details open>
          <summary>Hardware settings</summary>
          <div className="replay-controls">
            {hardware.map(([label, name, min, max]) => (
              <NumberField key={name} {...{ label, name, min, max }} step={name === "cores" ? "1" : "any"}
                value={draft.hardware[name]} onChange={(value) => setDraft((previous) => ({
                  ...previous, hardware: { ...previous.hardware, [name]: value },
                }))} />
            ))}
            <NumberField label="EMA smoothing" name="ema_alpha" min={0.001} max={1} value={draft.ema_alpha}
              onChange={(value) => update("ema_alpha", value)} />
          </div>
        </details>
      )}
    </>
  );
}
