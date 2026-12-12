export const API_URL = (import.meta.env.VITE_API_BASE_URL || "/api").replace(/\/$/, "");

export async function readApiResponse(response) {
  const data = await response.json().catch(() => null);
  if (response.ok && data) return data;
  const detail = data?.detail;
  if (Array.isArray(detail)) {
    throw new Error(detail.map(({ loc, msg }) => `${loc.slice(1).join(".") || "Workload"} — ${msg}`).join(". "));
  }
  throw new Error(typeof detail === "string" ? detail : `GreenSched API request failed (${response.status})`);
}

export const POLICY_NAMES = {
  round_robin: "Round Robin",
  greedy: "Greedy Least Loaded",
  edf: "Immediate EDF",
  renewable_edf: "Renewable EDF",
  ppo_guarded: "Guarded PPO",
  ppo_guarded_augmented: "Augmented PPO",
  dqn_guarded_augmented: "Augmented DQN",
};
