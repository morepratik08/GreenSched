export const initialWorkload = (servers) => ({
  jobs: 10, servers, seed: 42, arrival_interval: 1, horizon: "", deadline_offset: 0,
  renewable_fraction: "", renewable_phase: 0, renewable_threshold: 0.35, urgency_margin: 18,
  renewable_capacity_kw: "", idle_power_kw: 0.1, max_power_kw: 0.5, facility_multiplier: 1,
  hardware_runtime: false, ema_alpha: 0.3, dispatch_mode: "parallel",
  hardware: { cores: 4, clock_ghz: 3, operations_per_cycle: 2, cache_bandwidth_gb_s: 120, memory_bandwidth_gb_s: 24 },
});

export function workloadPayload(draft) {
  return {
    ...draft,
    horizon: draft.horizon === "" ? null : draft.horizon,
    renewable_fraction: draft.renewable_fraction === "" ? null : draft.renewable_fraction,
    renewable_capacity_kw: draft.renewable_capacity_kw === "" ? null : draft.renewable_capacity_kw,
  };
}
