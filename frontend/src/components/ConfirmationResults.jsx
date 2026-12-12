import { useEffect, useState } from "react";
import { API_URL, POLICY_NAMES, readApiResponse } from "../comparisonPolicies";

function changeLabel(value, unit) {
  if (value === null) return "—";
  const rounded = Number(value.toFixed(2));
  return `${rounded > 0 ? "+" : ""}${rounded.toFixed(2)}${unit}`;
}

export default function ConfirmationResults() {
  const [snapshot, setSnapshot] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    async function loadResults() {
      try {
        const response = await fetch(`${API_URL}/benchmark/confirmation`, { signal: controller.signal });
        setSnapshot(await readApiResponse(response));
      } catch (error) {
        if (!controller.signal.aborted) setError(error.message);
      }
    }
    loadResults();
    return () => controller.abort();
  }, []);

  return (
    <section className="simulation-card saved-replay" aria-labelledby="confirmation-title">
      <h3 id="confirmation-title">Archived Phase 5C benchmark</h3>
      <p>
        Nine checkpoints evaluated against immediate EDF across 100 matched cases with fixed runtime and single dispatch.
        To pass, a checkpoint had to preserve completions and stay within two percentage points of EDF’s
        on-time rate in every scenario.
      </p>
      {error && <p className="error-message" role="alert">{error}</p>}
      {!snapshot && !error && <p role="status">Loading benchmark results…</p>}
      {snapshot && (
        <div className="table-container">
          <table aria-label="Confirmation results by training seed">
            <thead>
              <tr>
                <th scope="col">Policy</th>
                <th scope="col">Training seed</th>
                <th scope="col">Service target</th>
                <th scope="col">Worst on-time gap</th>
                <th scope="col">Synthetic grid Wh/job change</th>
                <th scope="col">Borg grid Wh/job change</th>
              </tr>
            </thead>
            <tbody>
              {snapshot.rows.map((row) => (
                <tr key={`${row.family}-${row.seed}`}>
                  <th scope="row">{POLICY_NAMES[row.family]}</th>
                  <td>{row.seed}</td>
                  <td>{row.passes_service ? "Met" : "Missed"}</td>
                  <td>{changeLabel(row.worst_on_time_gap_pp, " pp")}</td>
                  <td>{changeLabel(row.synthetic_grid_change_pct, "%")}</td>
                  <td>{changeLabel(row.borg_grid_change_pct, "%")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
