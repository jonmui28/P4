"""Score the paired replay and log its provenance and uncertainty."""
import csv
import json
from pathlib import Path
import sys

import numpy as np

from research_factory import generic_campaign as campaign, tracking
from measurement import METHODS

ROOT = Path(__file__).resolve().parent


def summarize(data):
    values = np.asarray(data, dtype=float)
    if values.shape != (12, 2) or not np.isfinite(values).all():
        raise ValueError("The paired analysis needs 12 complete starts for both methods.")
    rng = np.random.default_rng(19019869)
    samples = rng.integers(len(values), size=(10_000, len(values)))
    draws = values[samples].mean(axis=1)
    leave_one_out = (values.sum(axis=0) - values) / (len(values) - 1)
    return {method: {"mean": float(values[:, i].mean()),
                     "ci95": np.quantile(draws[:, i], [0.025, 0.975]).tolist(),
                     "leave_one_start_out_range": [float(leave_one_out[:, i].min()),
                                                   float(leave_one_out[:, i].max())],
                     "positive_starts": int(np.count_nonzero(values[:, i] > 0))}
            for i, method in enumerate(METHODS)}


def main():
    charter = campaign.load_charter(Path(sys.argv[1]), ROOT)
    state = campaign._state(ROOT, charter)
    events = [event for event in campaign._events(ROOT, charter) if event["type"] == "completed"]
    source = json.loads((ROOT / "runs/input/archived-regret.json").read_text(encoding="utf-8"))
    rows, interactions = [], []
    for start, event in zip(range(12), events, strict=True):
        path = state / "steps" / f"{event['step']:04d}" / "response.json"
        response = json.loads(path.read_text(encoding="utf-8"))
        if (response["start"] != start or response["observations"]["new_acquisitions"] != 0 or
                response["parent_mlflow_run_id"] != source["starts"][start]["mlflow_run_id"]):
            raise ValueError("Replay response does not match its archived start.")
        row = {"start": start}
        for method in METHODS:
            values = response["methods"][method]
            row.update({f"{method}_{cell}_benefit": value for cell, value in values["benefit"].items()})
            row.update({f"{method}_{key}": values[key] for key in
                        ("m1_p2_minus_p1", "m2_p2_minus_p1", "interaction")})
        rows.append(row)
        interactions.append([row[f"{method}_interaction"] for method in METHODS])
    effects = summarize(interactions)
    summary = {"charter_id": charter["charter_id"], "parent_charter": source["parent"],
               "parent_charter_sha256": source["parent_charter_sha256"], "measurements": len(rows),
               "new_acquisitions": 0, "holdback_evaluated": False, "interaction": effects,
               "bootstrap_replicates": 10_000}
    output = state / "summary"
    output.mkdir(exist_ok=True)
    (output / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False)+"\n",encoding="utf-8")
    with (output / "paired-interactions.csv").open("w",encoding="utf-8",newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    last = events[-1]
    client = tracking.recorded_client(ROOT, last["mlflow_tracking_uri"])
    for method, effect in effects.items():
        client.log_metric(last["mlflow_run_id"], f"interaction.{method}.mean", effect["mean"])
    client.log_artifacts(last["mlflow_run_id"], str(output), artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
