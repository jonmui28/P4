"""Evaluate sealed cross-modal predictions against unseen spectra and properties."""

import csv
import json
import sys
from pathlib import Path

import numpy as np
from scipy.special import ndtri
from scipy.stats import spearmanr, t

from research_factory import generic_campaign as campaign, tracking
from measurement import CHECKPOINTS, MODELS

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
COVERAGE = 0.90


def decode(record, coords=None):
    encoded = np.asarray(record["coords"] if coords is None else coords, dtype=float)
    return encoded @ np.asarray(record["basis"]) + np.asarray(record["offset"])


def spectral_metrics(row, observed, truth):
    denominator = np.sum((truth - observed.mean(axis=0))**2)
    if denominator <= 0:
        raise ValueError("Prefix-mean spectral reference has zero held-out error.")
    paired = row["spectrum"]["paired"]
    encoder = row["evaluator_xrd_encoder"]
    xrd_coords = ((truth - np.array(encoder["center"])) / np.array(encoder["scale"])) @ np.array(encoder["weights"])
    xrd_coords += np.array(encoder["bias"])
    decoded = {"paired": decode(paired), "pca": decode(row["spectrum"]["pca"]),
               "xrd_only": decode(paired, xrd_coords)}
    if any(scan.shape != truth.shape or not np.isfinite(scan).all() for scan in decoded.values()):
        raise ValueError("Invalid held-out spectral forecasts.")
    return {f"xrd_nrmse_{name}": float(np.sqrt(np.sum((scans - truth)**2) / denominator))
            for name, scans in decoded.items()}


def property_metrics(prediction, truth, eligible, span):
    mu = np.array(prediction["mean"])
    std = np.array(prediction["std"])
    if mu.shape != truth.shape or std.shape != truth.shape or not np.isfinite(mu).all() or not np.isfinite(std).all() or np.any(std < 0):
        raise ValueError("Invalid sealed property forecasts.")
    count = max(1, int(np.ceil(len(truth) / 10)))
    true_best = np.lexsort((eligible, -truth))[:count]
    predicted_best = np.lexsort((eligible, -mu))[:count]
    error = np.abs(mu - truth)
    half_width = ndtri((1 + COVERAGE) / 2) * std
    correlation = float(spearmanr(std, error).statistic) if np.ptp(std) and np.ptp(error) else None
    return {"top_decile_recall": len(np.intersect1d(true_best, predicted_best)) / count,
            "property_rmse": float(np.sqrt(np.mean(error**2)) / span),
            "coverage90": float(np.mean(error <= half_width)),
            "interval_width90": float(np.mean(2 * half_width) / span),
            "uncertainty_error_spearman": correlation}


def mean_present(values):
    finite = [value for value in values if value is not None]
    return float(np.mean(finite)) if finite else None


def pooled(values):
    finite = np.asarray([value for value in values if value is not None])
    mean = mean_present(values)
    low_high = None
    if len(finite) > 1:
        radius = float(t.ppf(0.975, len(finite) - 1) * finite.std(ddof=1) / np.sqrt(len(finite)))
        low_high = [mean - radius, mean + radius]
    return {"mean": mean, "ci95": low_high, "libraries": len(finite)}


def evaluate(responses, data, names):
    starts, spectra, properties = data["histories"], data["xrd"], data["y"]
    if len(responses) != 12 or {row["start_id"] for row in responses} != set(range(12)):
        raise ValueError("Missing or repeated start blocks.")
    rows = []
    posterior_controls = 0
    no_ranking_choice = 0
    for response in sorted(responses, key=lambda block: block["start_id"]):
        start = response["start_id"]
        if [entry["library"] for entry in response["libraries"]] != names:
            raise ValueError("Sealed libraries do not match the archive.")
        for slot, library in enumerate(response["libraries"]):
            if [row["checkpoint"] for row in library["checkpoints"]] != list(CHECKPOINTS):
                raise ValueError("Missing or repeated checkpoints.")
            span = float(np.ptp(properties[slot]))
            if not span > 0:
                raise ValueError("Invalid property scale.")
            for row in library["checkpoints"]:
                count = row["checkpoint"]
                history = starts[slot, start, :count]
                eligible = np.setdiff1d(np.arange(len(properties[slot])), history)
                if row["eligible"] != eligible.tolist() or set(row["property"]) != set(MODELS):
                    raise ValueError("Sealed predictions do not match the held-out candidate set.")
                if row["posterior_controls_verified"] != len(MODELS) * 2:
                    raise ValueError("Required archived posterior checks did not finish.")
                posterior_controls += row["posterior_controls_verified"]
                k = max(1, int(np.ceil(len(eligible) / 10)))
                no_ranking_choice += int(k == len(eligible))
                metrics = spectral_metrics(row, spectra[slot, history], spectra[slot, eligible])
                metrics["random_top_decile_recall"] = k / len(eligible)
                for model in MODELS:
                    for metric, value in property_metrics(row["property"][model], properties[slot, eligible], eligible, span).items():
                        metrics[f"{metric}_{model}"] = value
                metrics.update(xrd_pca_minus_pima=metrics["xrd_nrmse_pca"] - metrics["xrd_nrmse_paired"],
                               xrd_pima_minus_xrd_only=metrics["xrd_nrmse_paired"] - metrics["xrd_nrmse_xrd_only"],
                               ranking_pima_minus_pca=metrics["top_decile_recall_paired"] - metrics["top_decile_recall_pca"],
                               ranking_pima_minus_masked=metrics["top_decile_recall_paired"] - metrics["top_decile_recall_masked"])
                rows.append({"library": names[slot], "start": start, "checkpoint": count,
                             "heldout_candidates": len(eligible), **metrics})
    metrics = [key for key in rows[0] if key not in {"library", "start", "checkpoint", "heldout_candidates"}]
    by_library = {}
    for name in names:
        subset = [row for row in rows if row["library"] == name]
        by_library[name] = {
            metric: mean_present([mean_present([row[metric] for row in subset if row["start"] == start])
                                  for start in range(12)])
            for metric in metrics
        }
    aggregate = {metric: pooled([row[metric] for row in by_library.values()]) for metric in metrics}
    defined = {model: sum(row[f"uncertainty_error_spearman_{model}"] is not None for row in rows) for model in MODELS}
    summary = {
        "library_count": len(names), "histories": len(names) * 12, "prediction_sets": len(rows),
        "heldout_candidate_forecasts_per_model": sum(row["heldout_candidates"] for row in rows),
        "greedy_controls_verified": len(rows) * len(MODELS), "new_acquisitions": 0, "physical_measurements": 0,
        "posterior_controls_verified": posterior_controls, "prefixes_without_ranking_choice": no_ranking_choice,
        "nominal_coverage": COVERAGE, "defined_uncertainty_correlations": defined, "metrics": aggregate,
        "by_library": by_library,
        "by_checkpoint": {str(count): {
            metric: mean_present([row[metric] for row in rows if row["checkpoint"] == count]) for metric in metrics
        } for count in CHECKPOINTS},
    }
    return summary, rows


def main():
    charter = campaign.load_charter(Path(sys.argv[1]), ROOT)
    state = campaign._state(ROOT, charter)
    completed = [event for event in campaign._events(ROOT, charter) if event["type"] == "completed"]
    responses = [
        json.loads((state / "steps" / f"{event['step']:04d}" / "response.json").read_text(encoding="utf-8"))
        for event in completed
    ]
    manifest = json.loads((INPUT / "manifest.json").read_text(encoding="utf-8"))
    with np.load(INPUT / "replay.npz", allow_pickle=False) as data:
        summary, rows = evaluate(responses, data, manifest["libraries"])
    summary["charter_id"] = charter["charter_id"]
    output = state / "summary"
    output.mkdir(exist_ok=True)
    (output / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    with (output / "matched-prefixes.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    last = completed[-1]
    client = tracking.recorded_client(ROOT, last["mlflow_tracking_uri"])
    for name, metric in summary["metrics"].items():
        if metric["mean"] is not None:
            client.log_metric(last["mlflow_run_id"], f"cross_modal.{name}", metric["mean"])
    client.log_artifacts(last["mlflow_run_id"], str(output), artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
