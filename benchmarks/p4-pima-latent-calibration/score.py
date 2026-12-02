"""Fit scalar calibration on development forecasts and score disjoint libraries."""

import csv
import json
from pathlib import Path
import sys

import numpy as np
from scipy.stats import chi2, t

from measurement import CHECKPOINTS, INPUT, ROOT, fingerprint
from research_factory import generic_campaign as campaign, tracking

DIMENSIONS = 2
VARIANCE_FLOOR = 1e-8
LEVELS = {50: chi2.ppf(0.5, DIMENSIONS), 90: chi2.ppf(0.9, DIMENSIONS)}


def prepare(record):
    forecast = record["forecast"]
    if fingerprint(forecast) != record["forecast_sha256"]:
        raise ValueError("A forecast changed after sealing.")
    target, mean, variance, ridge = (np.asarray(data, dtype=float) for data in
                                     (record["target"], forecast["mean"], forecast["variance"], forecast["ridge_mean"]))
    count = 177 - record["checkpoint"]
    if (len(set(forecast["eligible"])) != count or
            any(arr.shape != (count, DIMENSIONS) or not np.isfinite(arr).all() for arr in (target, mean, variance, ridge))
            or np.any(variance <= 0)):
        raise ValueError("An episode has invalid forecasts or held-out data.")
    return target - mean, variance, target - ridge, np.asarray(forecast["latent_scale"])


def group_means(rows, key):
    names = sorted({row["library"] for row in rows})
    return {name: float(np.mean([row[key] for row in rows if row["library"] == name])) for name in names}


def individual_metrics(error, variance):
    distance = np.sum(error**2 / variance, axis=1)
    nll = 0.5 * (DIMENSIONS * np.log(2 * np.pi) + np.log(variance).sum(axis=1) + distance)
    return {"nll": float(nll.mean()),
            **{f"coverage{level}": float(np.mean(distance <= threshold)) for level, threshold in LEVELS.items()}}


def development_calibration(rows):
    calibration = []
    for record, (error, variance, ridge_error, _) in rows:
        calibration.append({"library": record["library"],
                            "scale": float(np.mean(error**2 / np.maximum(variance, VARIANCE_FLOOR))),
                            "ridge_variance": float(np.mean(ridge_error**2))})
    return {
        name: max(float(np.mean(list(group_means(calibration, name).values()))), VARIANCE_FLOOR)
        for name in ("scale", "ridge_variance")
    }


def score_prefix(record, arrays, calibrator):
    error, variance, ridge_error, latent_scale = arrays
    residual_variance = calibrator["ridge_variance"]
    raw = individual_metrics(error, np.maximum(variance, VARIANCE_FLOOR))
    scaled = individual_metrics(error, np.maximum(variance * calibrator["scale"], VARIANCE_FLOOR))
    ridge = individual_metrics(ridge_error, np.full_like(variance, residual_variance))
    return {
        "cohort": record["cohort"], "library": record["library"], "start": record["start"],
        "checkpoint": record["checkpoint"], "candidates": len(error),
        **{f"{label}_{key}": value for label, metrics in (("raw", raw), ("scaled", scaled), ("ridge", ridge))
           for key, value in metrics.items()},
        "scaled_log_gain_over_ridge": ridge["nll"] - scaled["nll"],
        "scaled_log_gain_over_raw": raw["nll"] - scaled["nll"],
        "pima_rmse": float(np.sqrt(np.mean((error / latent_scale)**2))),
        "ridge_rmse": float(np.sqrt(np.mean((ridge_error / latent_scale)**2))),
        "whitened_bias": float(np.linalg.norm(error.mean(axis=0)) / np.sqrt(residual_variance)),
        "raw_floor_count": int(np.sum(variance < VARIANCE_FLOOR)),
        "scaled_floor_count": int(np.sum(variance * calibrator["scale"] < VARIANCE_FLOOR)),
    }


def interval(values):
    sample = np.asarray(list(values))
    avg = float(sample.mean())
    radius = float(t.ppf(0.975, len(sample) - 1) * sample.std(ddof=1) / np.sqrt(len(sample)))
    return {"mean": avg, "ci95": [avg - radius, avg + radius]}


def group_summary(rows):
    first = rows[0]
    columns = [key for key in first if key not in {"cohort", "library", "start", "checkpoint", "candidates"}]
    library = {key: group_means(rows, key) for key in columns}
    return {"averages": {key: interval(data.values()) for key, data in library.items()},
            "library_means": library}


def gate(validation):
    statistics = validation["averages"]
    libraries = validation["library_means"]
    conditions = {
        "log_gain_at_least_0.10": statistics["scaled_log_gain_over_ridge"]["mean"] >= 0.10,
        "positive_log_gain_in_at_least_7_libraries": sum(v > 0 for v in libraries["scaled_log_gain_over_ridge"].values()) >= 7,
        "low_bias_in_at_least_7_libraries": sum(v <= 0.35 for v in libraries["whitened_bias"].values()) >= 7,
    }
    for level in LEVELS:
        key = f"scaled_coverage{level}"
        nominal = level / 100
        conditions[f"pooled_coverage{level}"] = abs(statistics[key]["mean"] - nominal) <= 0.10
        conditions[f"library_coverage{level}"] = sum(abs(v - nominal) <= 0.15 for v in libraries[key].values()) >= 7
    return {"conditions": conditions, "passes": all(conditions.values())}


def evaluate(blocks):
    if len(blocks) != 12 or {block["start"] for block in blocks} != set(range(12)):
        raise ValueError("Expected all 12 archived start indices.")
    episodes = [
        {**episode, "start": block["start"]}
        for block in blocks for episode in block["prefixes"]
    ]
    if (len(episodes) != 384 or sum(row["mean_ei_parity"] for row in episodes) != 192
            or len({(row["cohort"], row["library"], row["start"], row["checkpoint"]) for row in episodes}) != 384):
        raise ValueError("Expected 384 unique forecasts and 192 mean-EI parity checks.")
    manifest = json.loads((INPUT / "replay-rows.json").read_bytes())
    for row in episodes:
        frozen = manifest[row["cohort"]][row["library"]][row["start"]][str(row["checkpoint"])]
        if row["forecast"]["eligible"] != frozen["heldout"] or set(frozen["observed"]).intersection(frozen["heldout"]):
            raise ValueError("The audited rows differ from the frozen held-out candidate pool.")
    scored = []
    snapshots = {}
    for count in CHECKPOINTS:
        dev = [(row, prepare(row)) for row in episodes if row["checkpoint"] == count and row["cohort"] == "development"]
        validation = [row for row in episodes if row["checkpoint"] == count and row["cohort"] == "validation"]
        if len(dev) != 96 or len(validation) != 96:
            raise ValueError("Expected 8 libraries by 12 starts for each cohort and checkpoint.")
        constants = development_calibration(dev)
        rows = [score_prefix(row, spec, constants) for row, spec in dev]
        rows.extend(score_prefix(row, prepare(row), constants) for row in validation)
        scored.extend(rows)
        summaries = {cohort: group_summary([row for row in rows if row["cohort"] == cohort])
                     for cohort in ("development", "validation")}
        snapshots[str(count)] = {"calibration": constants, **summaries, "gate": gate(summaries["validation"])}
    return {
        "prefixes": len(episodes), "historical_choices_reproduced": 192,
        "physical_measurements": 0, "new_acquisitions": 0, "checkpoints": snapshots,
        "advance_to_sequential": all(item["gate"]["passes"] for item in snapshots.values()),
        "metric_prefix": "pima_latent_calibration",
        "metrics": {f"{count}_heldout_{key}": snapshot["validation"]["averages"][key]
                    for count, snapshot in snapshots.items()
                    for key in ("scaled_log_gain_over_ridge", "scaled_coverage50", "scaled_coverage90", "pima_rmse", "ridge_rmse")},
    }, scored


def main():
    charter = campaign.load_charter(Path(sys.argv[1]), ROOT)
    state = campaign._state(ROOT, charter)
    completed = [event for event in campaign._events(ROOT, charter) if event["type"] == "completed"]
    blocks = [json.loads((state / "steps" / f"{e['step']:04d}" / "response.json").read_bytes())
              for e in completed]
    result, rows = evaluate(blocks)
    output = state / "summary"
    output.mkdir(exist_ok=True)
    (output / "summary.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    with (output / "latent-calibration-prefixes.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    last = completed[-1]
    client = tracking.recorded_client(ROOT, last["mlflow_tracking_uri"])
    for name, value in result["metrics"].items():
        client.log_metric(last["mlflow_run_id"], f"pima_latent_calibration.{name}", value["mean"])
    client.log_artifacts(last["mlflow_run_id"], str(output), artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
