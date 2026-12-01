"""Score the sealed PCA structure uncertainty selections using archived truth."""

import csv
import json
from pathlib import Path
import sys

import numpy as np
from scipy.linalg import solve_triangular
from scipy.stats import chi2, t
from threadpoolctl import threadpool_limits

from research_factory import generic_campaign as campaign, tracking
from measurement import CHECKPOINTS, INPUT, ROOT

METRICS = ("ridge_regret", "integrated_regret", "regret_gain", "sensitivity_regret", "sensitivity_regret_gain",
           "changed_choice", "positive_gain", "negative_gain", "quadrature_agreement", "structure_coverage90")


def evaluate_prefix(row, eligible, y, scans):
    if eligible.tolist() != row["eligible"] or set(row["choices"]) != {"ridge", "integrated_25", "integrated_15"}:
        raise ValueError("Missing sealed choices or candidate mismatch.")
    predicted = np.asarray(row["structure_mean"])
    variance = np.asarray(row["scalar_latent_variance"])
    covariance = np.asarray(row["output_covariance"])
    scores = (scans - row["origin"]) @ np.asarray(row["basis"]).T
    targets = (scores - row["feature_center"]) / row["feature_scale"]
    errors = (targets - predicted) / np.sqrt(variance[:, None])
    standardized = solve_triangular(np.linalg.cholesky(covariance), errors.T, lower=True)
    coverage = float(np.mean(np.sum(standardized**2, axis=0) <= chi2.ppf(0.90, df=2)))
    span = np.ptp(y)
    if span <= 0:
        raise ValueError("Archived library property range must be positive.")
    best = float(y[eligible].max())
    choices = row["choices"]
    regrets = {}
    for key, choice in choices.items():
        ei = np.array(row["ei"][key])
        if ei.shape != eligible.shape or not np.isfinite(ei).all() or choice != eligible[np.argmax(ei)]:
            raise ValueError("Sealed choice differs from its recorded acquisition scores.")
        regrets[key] = float(100 * (best - y[choice]) / span)
    gain = regrets["ridge"] - regrets["integrated_25"]
    return {
        "ridge_regret": regrets["ridge"], "integrated_regret": regrets["integrated_25"],
        "regret_gain": gain, "sensitivity_regret": regrets["integrated_15"],
        "sensitivity_regret_gain": regrets["ridge"] - regrets["integrated_15"],
        "changed_choice": int(choices["ridge"] != choices["integrated_25"]),
        "positive_gain": int(gain > 0), "negative_gain": int(gain < 0),
        "quadrature_agreement": int(choices["integrated_25"] == choices["integrated_15"]),
        "structure_coverage90": coverage,
        "gp_mean_parity_max_abs": row["gp_mean_parity_max_abs"],
        **{f"{key}_choice": value for key, value in choices.items()},
    }


def describe(values):
    mean = float(np.mean(values))
    radius = float(t.ppf(0.975, len(values) - 1) * np.std(values, ddof=1) / np.sqrt(len(values)))
    return {"mean": mean, "ci95": [mean - radius, mean + radius], "libraries": len(values)}


def aggregate(rows, names):
    by_library = {
        name: {key: float(np.mean([row[key] for row in rows if row["library"] == name])) for key in METRICS}
        for name in names
    }
    return {key: describe([lib[key] for lib in by_library.values()]) for key in METRICS}, by_library


def evaluate(responses, data, names):
    if len(responses) != 12 or {item["start_id"] for item in responses} != set(range(12)):
        raise ValueError("Missing or repeated replay blocks.")
    rows = []
    histories, spectra, properties = (data[key] for key in ("histories", "xrd", "y"))
    for response in sorted(responses, key=lambda item: item["start_id"]):
        start = response["start_id"]
        if [lib["library"] for lib in response["libraries"]] != names:
            raise ValueError("Archive library order differs.")
        for slot, lib in enumerate(response["libraries"]):
            if [row["checkpoint"] for row in lib["checkpoints"]] != list(CHECKPOINTS):
                raise ValueError("Wrong checkpoint list.")
            y = properties[slot]
            for row in lib["checkpoints"]:
                n = row["checkpoint"]
                eligible = np.setdiff1d(np.arange(len(y)), histories[slot, start, :n])
                scored = evaluate_prefix(row, eligible, y, spectra[slot, eligible])
                rows.append({"library": names[slot], "start": start, "checkpoint": n, **scored})
    metrics, by_library = aggregate(rows, names)
    if not np.isclose(metrics["ridge_regret"]["mean"], 40.92471, rtol=0, atol=5.1e-6):
        raise ValueError("Archived PCA baseline regret differs from the earlier matched rescore.")
    by_checkpoint = {}
    for n in CHECKPOINTS:
        scores, _ = aggregate([row for row in rows if row["checkpoint"] == n], names)
        by_checkpoint[str(n)] = scores
    low, high = metrics["regret_gain"]["ci95"]
    decision = "integrated_ei_favored" if low > 0 else "baseline_favored" if high < 0 else "inconclusive"
    return {"library_count": len(names), "forecast_sets": len(rows), "new_acquisitions": 0,
            "physical_measurements": 0, "metric_prefix": "structure_gp", "decision": decision,
            "mean_parity_max_abs": max(row["gp_mean_parity_max_abs"] for row in rows),
            "counts": {key: sum(row[key] for row in rows)
                       for key in ("changed_choice", "positive_gain", "negative_gain", "quadrature_agreement")},
            "metrics": metrics, "by_library": by_library, "by_checkpoint": by_checkpoint}, rows


def main():
    charter = campaign.load_charter(Path(sys.argv[1]), ROOT)
    state = campaign._state(ROOT, charter)
    completed = [event for event in campaign._events(ROOT, charter) if event["type"] == "completed"]
    responses = [json.loads((state / "steps" / f"{event['step']:04d}" / "response.json").read_text())
                 for event in completed]
    names = json.loads((INPUT / "manifest.json").read_text())["libraries"]
    with np.load(INPUT / "replay.npz", allow_pickle=False) as data, threadpool_limits(limits=1):
        summary, rows = evaluate(responses, data, names)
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
    for key, value in summary["metrics"].items():
        client.log_metric(last["mlflow_run_id"], f"structure_gp.{key}", value["mean"])
    for n, metrics in summary["by_checkpoint"].items():
        for key, value in metrics.items():
            client.log_metric(last["mlflow_run_id"], f"structure_gp.n{n}_{key}", value["mean"])
    client.log_artifacts(last["mlflow_run_id"], str(output), artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
