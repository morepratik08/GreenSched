import { useEffect, useState } from "react";
import { API_URL, POLICY_NAMES } from "../comparisonPolicies";

function changeLabel(value, unit) {
  if (value === null) return "—";
  const rounded = Number(value.toFixed(2));
  return `${rounded > 0 ? "+" : ""}${rounded.toFixed(2)}${unit}`;
}

export default function ConfirmationResults() {
  const [rows, setRows] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    async function loadResults() {
      try {
        const response = await fetch(`${API_URL}/benchmark/confirmation`, { signal: controller.signal });
        if (!response.ok) {
          const { detail } = await response.json();
          throw new Error(detail || "Could not load the confirmation results.");
        }
        setRows(await response.json());
      } catch (error) {
        if (!controller.signal.aborted) setError(error.message);
      }
    }
    loadResults();
    return () => controller.abort();
  }, []);

  return (
    <section className="simulation-card saved-replay" aria-labelledby="confirmation-title">
      <h3 id="confirmation-title">Phase 5C benchmark results</h3>
      <p>
        All nine checkpoints evaluated against immediate EDF across 100 matched synthetic and Borg cases.
        To pass, a checkpoint had to preserve completions and stay within two percentage points of EDF’s
        on-time rate in every scenario.
      </p>
      {error && <p className="error-message" role="alert">{error}</p>}
      {!rows && !error && <p role="status">Loading benchmark results…</p>}
      {rows && (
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
              {rows.map((row) => (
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
