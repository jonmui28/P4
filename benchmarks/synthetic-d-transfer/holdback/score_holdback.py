"""Apply the prespecified confirmation rule to the held-out comparison."""
import json
from pathlib import Path
import sys

import numpy as np

from research_factory import generic_campaign as campaign, tracking

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
sys.path.insert(0, str(INPUT / "worker"))
sys.path.insert(0, str(INPUT))
from transfer_score import csv_table, evaluate

MARGIN = 0.02
CONTRASTS = ("pca_vs_composition", "nmf_vs_composition")


def confirmation(summary):
    measures = {}
    for key in CONTRASTS:
        mean = summary["equal_cell"]["paired"][key]["auc"]["mean"]
        cells = {lib: cell["paired"][key]["auc"]["mean"] for lib, cell in summary["by_library"].items()}
        if len(cells) != 4:
            raise ValueError("Confirmation needs four distinct holdback cells.")
        measures[key] = {"mean": mean, "by_cell": cells, "mean_at_least_margin": mean >= MARGIN,
                         "positive_in_every_cell": all(value > 0 for value in cells.values())}
        measures[key]["passes"] = measures[key]["mean_at_least_margin"] and measures[key]["positive_in_every_cell"]
    return {"margin": MARGIN, "policies": measures, "joint_pass": all(row["passes"] for row in measures.values())}


def main():
    charter = campaign.load_charter(Path(sys.argv[1]), ROOT)
    state = campaign._state(ROOT, charter)
    completed = [event for event in campaign._events(ROOT, charter) if event["type"] == "completed"]
    meta = json.loads((INPUT/"manifest.json").read_text(encoding="utf-8"))
    if (meta["split"] != "holdback" or meta["confirmation_margin"] != MARGIN or
            not meta["require_positive_in_each_cell"]):
        raise ValueError("The staged rule differs from the frozen rule.")
    results = [json.loads((state/"steps"/f"{event['step']:04d}"/"response.json").read_text(encoding="utf-8"))
               for event in completed]
    with np.load(INPUT/"holdback.npz",allow_pickle=False) as fixtures:
        summary, paired, swaps = evaluate(results, meta["libraries"], fixtures["starts"], fixtures["phase_fractions"])
    summary.update(charter_id=charter["charter_id"], split="holdback", holdback_evaluated=True,
                   fixture_manifest_sha256=meta["fixture_manifest_sha256"])
    summary["confirmation"] = confirmation(summary)
    output = state/"summary"
    output.mkdir(exist_ok=True)
    (output/"summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False)+"\n",encoding="utf-8")
    csv_table(output/"paired-library-starts.csv",paired)
    csv_table(output/"query-swaps.csv",swaps)
    last = completed[-1]
    client = tracking.recorded_client(ROOT,last["mlflow_tracking_uri"])
    for name, metrics in summary["equal_cell"]["paired"].items():
        client.log_metric(last["mlflow_run_id"],f"holdback.{name}.auc",metrics["auc"]["mean"])
    client.log_metric(last["mlflow_run_id"],"holdback.joint_confirmation",int(summary["confirmation"]["joint_pass"]))
    client.log_artifacts(last["mlflow_run_id"],str(output),artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
