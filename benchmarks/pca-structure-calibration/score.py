"""Evaluate structure forecasts in the sealed PCA basis and summarize matched contrasts."""

import csv
import json
from pathlib import Path
import sys

import numpy as np
from scipy.linalg import solve_triangular
from scipy.stats import chi2, t
from threadpoolctl import threadpool_limits

from research_factory import generic_campaign as campaign, tracking
from measurement import CHECKPOINTS, INPUT, LENGTHS, MODELS, ROOT

LEVELS = (50, 80, 90, 95)
METRICS = ("rmse", "nlpd", *(f"coverage{level}" for level in LEVELS), "area90")
CONTRASTS = {
    "scale_over_fixed": ("fixed_rbf", "scale_rbf"),
    "rbf_over_fixed": ("fixed_rbf", "tuned_rbf"),
    "matern_over_fixed": ("fixed_rbf", "tuned_matern32"),
    "matern_over_rbf": ("tuned_rbf", "tuned_matern32"),
}


def score_distribution(forecast, truth):
    mean = np.asarray(forecast["mean"])
    variance = np.asarray(forecast["variance"])
    if mean.shape != truth.shape or variance.shape != truth.shape[:1] or np.any(variance <= 0):
        raise ValueError("Forecast does not match held-out score pairs.")
    factor = np.linalg.cholesky(forecast["covariance"])
    log_sqrt_det = np.log(factor.diagonal()).sum()
    errors = truth - mean
    standardized = solve_triangular(factor, (errors / np.sqrt(variance[:, None])).T, lower=True)
    distance = np.sum(standardized**2, axis=0)
    nlpd = np.log(2 * np.pi) + log_sqrt_det + np.log(variance) + 0.5 * distance
    area = np.pi * chi2.ppf(0.90, 2) * np.exp(log_sqrt_det) * variance
    return {
        "rmse": float(np.sqrt(np.mean(errors**2))), "nlpd": float(np.mean(nlpd)),
        **{f"coverage{level}": float(np.mean(distance <= chi2.ppf(level/100, 2))) for level in LEVELS},
        "area90": float(np.mean(area)),
    }


def describe(values):
    mean = float(np.mean(values))
    radius = float(t.ppf(0.975, len(values)-1) * np.std(values, ddof=1) / np.sqrt(len(values)))
    return {"mean": mean, "ci95": [mean-radius, mean+radius], "libraries": len(values)}


def aggregate(rows, names):
    values = {model: {key: [
        np.mean([r[key] for r in rows if r["library"] == name and r["model"] == model])
        for name in names] for key in METRICS} for model in MODELS}
    by_arm = {model: {key: describe(lib_values) for key, lib_values in metrics.items()}
              for model, metrics in values.items()}
    effects = {label: {f"{key}_gain": describe(np.array(values[baseline][key])-values[treatment][key])
                      for key in ("nlpd", "rmse")}
               for label, (baseline, treatment) in CONTRASTS.items()}
    return by_arm, effects, values


def diagnostic(values):
    q25, median, q75 = np.quantile(values, [0.25, 0.5, 0.75])
    return {"median": float(median), "q25": float(q25), "q75": float(q75)}


def evaluate(responses, data, names):
    if len(responses) != 12 or {r["start_id"] for r in responses} != set(range(12)):
        raise ValueError("Missing or repeated sealed starts.")
    rows = []
    spectra, histories = data["xrd"], data["histories"]
    for response in sorted(responses, key=lambda r: r["start_id"]):
        start = response["start_id"]
        if [lib["library"] for lib in response["libraries"]] != names:
            raise ValueError("Sealed library order differs.")
        for slot, library in enumerate(response["libraries"]):
            if [row["checkpoint"] for row in library["checkpoints"]] != list(CHECKPOINTS):
                raise ValueError("Sealed checkpoints differ.")
            for row in library["checkpoints"]:
                n = row["checkpoint"]
                eligible = np.setdiff1d(np.arange(spectra.shape[1]), histories[slot, start, :n])
                if row["eligible"] != eligible.tolist() or set(row["forecasts"]) != set(MODELS):
                    raise ValueError("Sealed candidate IDs or models differ.")
                scans = spectra[slot, eligible]
                projected = (scans - row["origin"]) @ np.asarray(row["basis"]).T
                truth = (projected - row["feature_center"]) / row["feature_scale"]
                for model in MODELS:
                    forecast = row["forecasts"][model]
                    rows.append({"library": names[slot], "start": start, "checkpoint": n,
                                 "model": model, "length": forecast["length"],
                                 "loo_multiplier": row["loo_multiplier"],
                                 **score_distribution(forecast, truth)})
    by_arm, contrasts, library_values = aggregate(rows, names)
    if not np.isclose(by_arm["fixed_rbf"]["coverage90"]["mean"], 0.44946293718295893, rtol=0, atol=1e-12):
        raise ValueError("Fixed RBF coverage does not reproduce issue 23.")
    checkpoints = {}
    for n in CHECKPOINTS:
        arms, effects, _ = aggregate([r for r in rows if r["checkpoint"] == n], names)
        checkpoints[str(n)] = {"models": arms, "contrasts": effects}
    diagnostics = {"loo_multiplier": diagnostic([r["loo_multiplier"] for r in rows if r["model"]=="scale_rbf"])}
    for model in ("tuned_rbf", "tuned_matern32"):
        lengths = [row["length"] for row in rows if row["model"] == model]
        diagnostics[model] = {**diagnostic(lengths), "lower_grid_hits": lengths.count(LENGTHS[0]),
                              "upper_grid_hits": lengths.count(LENGTHS[-1])}
    metrics = {f"{model}_{key}": value for model, scores in by_arm.items() for key, value in scores.items()}
    metrics.update({f"{label}_{key}": value for label, scores in contrasts.items() for key, value in scores.items()})
    return {"library_count": len(names), "forecast_sets": len(rows)//len(MODELS),
            "new_acquisitions": 0, "physical_measurements": 0, "metric_prefix": "structure_calibration",
            "models": by_arm, "contrasts": contrasts, "metrics": metrics, "by_checkpoint": checkpoints,
            "diagnostics": diagnostics, "library_order": names, "library_values": library_values}, rows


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
        client.log_metric(last["mlflow_run_id"], f"structure_calibration.{key}", value["mean"])
    client.log_artifacts(last["mlflow_run_id"], str(output), artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
