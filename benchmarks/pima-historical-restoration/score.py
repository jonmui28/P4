"""Score the sealed historical forecasts against matched P4 held-out outcomes."""

import csv
import json
from pathlib import Path
import sys

import numpy as np

from research_factory import generic_campaign as campaign, tracking
from measurement import CHECKPOINTS

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
sys.path.insert(0, str(INPUT / "worker"))
from baseline_score import mean_present, pooled, property_metrics

PROPERTY_METRICS = ("top_decile_recall", "property_rmse", "coverage90",
                    "interval_width90", "uncertainty_error_spearman")


def restore_spectra(record, reference):
    encoded = np.asarray(record["coords"], dtype=np.float32)
    for index, layer in enumerate(record["layers"]):
        encoded = (encoded @ np.asarray(layer["weights"], dtype=np.float32).T
                   + np.asarray(layer["bias"], dtype=np.float32))
        if index < len(record["layers"]) - 1:
            encoded = np.tanh(encoded)
    square_root = encoded.astype(float) * np.asarray(record["scale"]) + np.asarray(record["center"])
    raw = np.maximum(square_root, 0)**2
    totals = raw.sum(axis=1, keepdims=True)
    predictions = np.divide(raw, totals, out=np.broadcast_to(reference, raw.shape).copy(), where=totals > 0)
    if not np.isfinite(predictions).all():
        raise ValueError("Non-finite inverse XRD transform.")
    return predictions, int(np.count_nonzero(totals == 0))


def score_prefix(row, training, truth, eligible, properties, baseline):
    mean_spectrum = training.mean(axis=0)
    forecasts, fallback = restore_spectra(row["xrd_decoder"], mean_spectrum)
    denominator = np.sum((truth - mean_spectrum)**2)
    if forecasts.shape != truth.shape or denominator <= 0:
        raise ValueError("Sealed spectra cannot be scored against this common prefix.")
    xrd = float(np.sqrt(np.sum((forecasts - truth)**2) / denominator))
    span = float(np.ptp(properties))
    qa = property_metrics(row, properties[eligible], eligible, span)
    best_eligible = float(properties[eligible].max())
    regrets = {}
    for key in ("greedy", "ei"):
        selected = row[f"{key}_choice"]
        if selected not in eligible:
            raise ValueError("Historical model selected an ineligible candidate.")
        regrets[f"next_choice_regret_{key}"] = 100 * (best_eligible - float(properties[selected])) / span
    output = {
        "xrd_nrmse_restored": xrd, "zero_spectrum_fallbacks": fallback,
        "xrd_nrmse_p4": float(baseline["xrd_nrmse_paired"]), "xrd_nrmse_pca": float(baseline["xrd_nrmse_pca"]),
        "xrd_gain_over_p4": float(baseline["xrd_nrmse_paired"]) - xrd,
        "xrd_gain_over_pca": float(baseline["xrd_nrmse_pca"]) - xrd,
        **regrets,
    }
    for key in PROPERTY_METRICS:
        output[f"{key}_restored"] = qa[key]
        output[f"{key}_p4"] = float(baseline[f"{key}_paired"])
        output[f"{key}_pca"] = float(baseline[f"{key}_pca"])
    output["top_decile_gain_over_p4"] = qa["top_decile_recall"] - output["top_decile_recall_p4"]
    output["top_decile_gain_over_pca"] = qa["top_decile_recall"] - output["top_decile_recall_pca"]
    return output


def evaluate(responses, data, names, baseline_rows):
    if len(responses) != 12 or {response["start_id"] for response in responses} != set(range(12)):
        raise ValueError("Missing or repeated start block.")
    baseline = {
        (row["library"], int(row["start"]), int(row["checkpoint"])): row
        for row in baseline_rows if int(row["checkpoint"]) in CHECKPOINTS
    }
    if set(baseline) != {(name, start, count) for name in names for start in range(12) for count in CHECKPOINTS}:
        raise ValueError("The matched P4 baseline does not cover the frozen replay.")
    spectra, properties, starts = (data[key] for key in ("xrd", "y", "histories"))
    output, anchors, environments = [], [], []
    for response in sorted(responses, key=lambda row: row["start_id"]):
        start = response["start_id"]
        anchor = response["historical_anchor"]
        if anchor["pair"] != start + 1:
            raise ValueError("Historical anchor differs from the frozen pair.")
        anchors.append(anchor)
        environments.append(response["worker_environment"])
        if [row["library"] for row in response["libraries"]] != names:
            raise ValueError("Sealed library order differs from the frozen archive.")
        for slot, block in enumerate(response["libraries"]):
            name = block["library"]
            if [row["checkpoint"] for row in block["checkpoints"]] != list(CHECKPOINTS):
                raise ValueError("Missing or repeated checkpoint.")
            for row in block["checkpoints"]:
                count = row["checkpoint"]
                ids = starts[slot, start, :count]
                eligible = np.setdiff1d(np.arange(len(properties[slot])), ids)
                if row["eligible"] != eligible.tolist():
                    raise ValueError("Historical held-out candidates differ from the matched baseline.")
                saved = baseline[name, start, count]
                if int(saved["heldout_candidates"]) != len(eligible):
                    raise ValueError("Historical and P4 held-out pool sizes differ.")
                stats = score_prefix(row, spectra[slot, ids], spectra[slot, eligible], eligible, properties[slot], saved)
                output.append({"library": name, "start": start, "checkpoint": count,
                               "heldout_candidates": len(eligible), **stats})
    if any(env != environments[0] for env in environments):
        raise ValueError("Historical numerical environment differs across blocks.")
    keys = [key for key in output[0] if key not in {"library", "start", "checkpoint", "heldout_candidates", "zero_spectrum_fallbacks"}]
    by_library = {
        name: {key: mean_present([row[key] for row in output if row["library"] == name]) for key in keys}
        for name in names
    }
    metrics = {key: pooled([row[key] for row in by_library.values()]) for key in keys}
    baseline_count = len(output)
    summary = {
        "library_count": len(names), "forecast_sets": baseline_count, "heldout_candidates": sum(row["heldout_candidates"] for row in output),
        "new_acquisitions": 0, "physical_measurements": 0, "numerical_environment": environments[0],
        "anchor_count": len(anchors), "anchor_candidates_reproduced": sum(a["candidate"] == a["expected_candidate"] for a in anchors),
        "anchor_max_abs_mean_residual": max(abs(a["mean_residual_std_units"]) for a in anchors),
        "anchor_max_abs_std_residual": max(abs(a["std_residual_std_units"]) for a in anchors),
        "anchor_checks": anchors, "zero_spectrum_fallbacks": sum(row["zero_spectrum_fallbacks"] for row in output),
        "metrics": metrics, "by_library": by_library,
        "by_checkpoint": {str(count): {
            key: mean_present([row[key] for row in output if row["checkpoint"] == count]) for key in keys
        } for count in CHECKPOINTS},
    }
    return summary, output


def main():
    charter = campaign.load_charter(Path(sys.argv[1]), ROOT)
    state = campaign._state(ROOT, charter)
    events = [event for event in campaign._events(ROOT, charter) if event["type"] == "completed"]
    responses = [json.loads((state / "steps" / f"{event['step']:04d}" / "response.json").read_text(encoding="utf-8"))
                 for event in events]
    manifest = json.loads((INPUT / "manifest.json").read_text(encoding="utf-8"))
    with (INPUT / "p4-matched-prefixes.csv").open(newline="", encoding="utf-8") as handle:
        baseline = list(csv.DictReader(handle))
    with np.load(INPUT / "replay.npz", allow_pickle=False) as data:
        summary, rows = evaluate(responses, data, manifest["libraries"], baseline)
    summary["charter_id"] = charter["charter_id"]
    output = state / "summary"
    output.mkdir(exist_ok=True)
    (output / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    with (output / "matched-prefixes.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    last = events[-1]
    client = tracking.recorded_client(ROOT, last["mlflow_tracking_uri"])
    for key, value in summary["metrics"].items():
        if value["mean"] is not None:
            client.log_metric(last["mlflow_run_id"], f"restoration.{key}", value["mean"])
    client.log_metric(last["mlflow_run_id"], "restoration.anchor_candidates_reproduced", summary["anchor_candidates_reproduced"])
    client.log_artifacts(last["mlflow_run_id"], str(output), artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
