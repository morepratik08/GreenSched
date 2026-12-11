import SavedReplay from "../components/SavedReplay";
import ConfirmationResults from "../components/ConfirmationResults";

export default function Comparison() {
  return (
    <div>
      <div className="page-heading">
        <div>
          <h2>Scheduler Comparison</h2>
          <p>Run schedulers on the same workload and review the confirmed results across training seeds.</p>
        </div>
      </div>
      <SavedReplay />
      <ConfirmationResults />
    </div>
  );
}
