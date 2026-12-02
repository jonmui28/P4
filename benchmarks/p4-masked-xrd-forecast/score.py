"""Compare sealed forecasts, measured candidate XRD and composition alone."""

import csv
import json
from pathlib import Path
import sys

import numpy as np
from scipy.stats import t
from threadpoolctl import threadpool_limits

from research_factory import generic_campaign as campaign, tracking
from measurement import INPUT, ROOT, SIMPLEX, archive, context, features, predict_spectra, spectral_acquisition


ARMS = ("composition", "actual", "forecast")
METRICS = ("regret", "top_decile_recall", "best_mean_rank")
LOSS_MARGIN = 2.0


def score_inputs(block, sealed, x, scans):
    eligible, query, base, fit, incumbent = context(block, x)
    if sealed["history"] != block["history"] or not np.array_equal(eligible, sealed["eligible"]):
        raise ValueError("Forecast record uses a different history or candidate pool.")
    observed = scans[block["history"]]
    actual = scans[eligible]
    mixture = np.asarray(sealed["mixture"])
    if (mixture.shape != (len(eligible), len(observed)) or np.any(mixture < 0)
            or not np.allclose(mixture.sum(1), 1, atol=1e-12, rtol=0)):
        raise ValueError("Forecast is not a mixture of the permitted observed spectra.")
    predicted = predict_spectra(mixture, observed)
    actual_scores, actual_similarity = spectral_acquisition(query, base, fit, incumbent, observed, actual)
    predicted_scores, predicted_similarity = spectral_acquisition(query, base, fit, incumbent, observed, predicted)
    for key, values in zip(("mean", "std", "ei"), predicted_scores, strict=True):
        if not np.allclose(values, sealed[key], atol=1e-11, rtol=0):
            raise ValueError(f"Sealed forecast {key} did not reproduce.")
    forecasts = {"composition": base.acquisition(query, incumbent), "actual": actual_scores,
                 "forecast": predicted_scores}
    choices = {name: int(np.argmax(values[2])) for name, values in forecasts.items()}
    if eligible[choices["forecast"]] != sealed["choice"]:
        raise ValueError("Sealed forecast selection did not reproduce.")
    squared_hellinger = np.sum((predicted - actual)**2, axis=1) / 2
    errors = None if actual_similarity is None else fit["weight"] * np.abs(predicted_similarity - actual_similarity).mean(axis=1)
    return eligible, forecasts, choices, squared_hellinger, errors


def outcomes(block, sealed, evaluated, y, reference):
    eligible, forecasts, choices, squared_error, similarity_error = evaluated
    truth = y[eligible]
    span = float(np.ptp(y))
    if span <= 0 or not np.isclose(block["sealed"]["incumbent"], y[block["history"]].max(), atol=1e-12, rtol=0):
        raise ValueError("Archived property range or observed incumbent differs.")
    ranking = np.lexsort((eligible, -truth))
    top_n = (len(eligible) + 9) // 10
    top = ranking[:top_n]
    a, b = choices["actual"], choices["forecast"]
    row = {"start": block["start"], "checkpoint": len(block["history"]), "length": sealed["length"],
           "spectral_weight": block["sealed"]["additive"]["spectral"]["weight"],
           "switch": int(a != b), "spectrum_hellinger_rmse": float(np.sqrt(squared_error.mean())),
           "top_decile_hellinger_rmse": float(np.sqrt(squared_error[top].mean())),
           "actual_pick_hellinger": float(np.sqrt(squared_error[a])),
           "forecast_pick_hellinger": float(np.sqrt(squared_error[b])),
           "weighted_kernel_mae": None if similarity_error is None else float(similarity_error.mean()),
           "actual_pick_kernel_mae": None if similarity_error is None else float(similarity_error[a]),
           "forecast_pick_kernel_mae": None if similarity_error is None else float(similarity_error[b]),
           "actual_ei_margin": float(forecasts["actual"][2][a] - forecasts["actual"][2][b]),
           "forecast_ei_margin": float(forecasts["forecast"][2][b] - forecasts["forecast"][2][a])}
    for arm in ARMS:
        mean, _, _ = forecasts[arm]
        order = np.lexsort((eligible, -mean))
        choice = choices[arm]
        row.update({f"{arm}_choice": int(eligible[choice]), f"{arm}_property": float(truth[choice]),
                    f"{arm}_regret": float(100 * (truth.max() - truth[choice]) / span),
                    f"{arm}_top_decile_recall": float(100 * len(np.intersect1d(top, order[:top_n])) / top_n),
                    f"{arm}_best_mean_rank": int(np.flatnonzero(order == ranking[0])[0]) + 1})
    for arm, prior in (("composition", "composition"), ("actual", "spectral")):
        for metric in ("choice", *METRICS):
            if not np.isclose(row[f"{arm}_{metric}"], float(reference[f"{prior}_{metric}"]), atol=1e-10, rtol=0):
                raise ValueError(f"P4 #34 {prior} {metric} did not reproduce.")
    for metric in METRICS:
        sign = -1 if metric == "top_decile_recall" else 1
        for arm in ("actual", "forecast"):
            row[f"{arm}_gain_{metric}"] = sign * (row[f"composition_{metric}"] - row[f"{arm}_{metric}"])
        row[f"forecast_loss_{metric}"] = sign * (row[f"forecast_{metric}"] - row[f"actual_{metric}"])
    return row


def summarize(rows):
    metrics = {}
    starts = sorted({row["start"] for row in rows})
    fields = [key for key in rows[0] if key.endswith(METRICS + ("hellinger_rmse",))]
    for key in fields:
        data = np.array([np.mean([row[key] for row in rows if row["start"] == start]) for start in starts])
        mean = float(data.mean())
        radius = float(t.ppf(0.975, len(data) - 1) * data.std(ddof=1) / np.sqrt(len(data)))
        metrics[key] = {"mean": mean, "ci95": [mean - radius, mean + radius]}
    shifts = [row for row in rows if row["switch"]]
    positive = sum(row["forecast_loss_regret"] < -1e-10 for row in shifts)
    negative = sum(row["forecast_loss_regret"] > 1e-10 for row in shifts)
    return {"prefixes": len(rows), "starts": len(starts), "metrics": metrics, "changes": len(shifts),
            "changes_better": positive, "changes_worse": negative, "changes_tied": len(shifts) - positive - negative,
            "positive_xrd_weight": sum(row["spectral_weight"] > 0 for row in rows)}


def evaluate(prefixes):
    recorded = {(p["start"], len(p["history"])): p for p in prefixes}
    blocks = json.loads((INPUT / "sealed-fits.json").read_text())
    expected = {(start, n) for start in range(24) for n in (10, 20)}
    with (INPUT / "reference.csv").open(newline="", encoding="utf-8") as file:
        references = {(int(row["start"]), int(row["checkpoint"])): row for row in csv.DictReader(file)}
    if len(prefixes) != 48 or set(recorded) != expected or set(references) != expected:
        raise ValueError("Expected 48 paired #34 histories.")
    with archive() as data, threadpool_limits(limits=1):
        x, scans = data["x2"] @ SIMPLEX, features(data["x1"])
        evaluated = [(block, score_inputs(block, recorded[(block["start"], len(block["history"]))], x, scans))
                     for block in blocks]
        y = data["y"]
        rows = []
        for block, result in evaluated:
            key = (block["start"], len(block["history"]))
            rows.append(outcomes(block, recorded[key], result, y, references[key]))
    groups = {"pooled": summarize(rows), **{str(n): summarize([row for row in rows if row["checkpoint"] == n]) for n in (10, 20)}}
    pooled = groups["pooled"]["metrics"]
    return {"reports": groups, "metrics": pooled, "practical_loss_margin": LOSS_MARGIN,
            "primary_gate": pooled["forecast_gain_regret"]["ci95"][0] > 0 and pooled["forecast_loss_regret"]["ci95"][1] < LOSS_MARGIN,
            "reference_integrity_checks": 48, "new_acquisitions": 0, "physical_measurements": 0, "property_gp_refits": 0,
            "metric_prefix": "masked_xrd_forecast", "comparison_csv": "nbvmno-prefixes.csv"}, rows


def main():
    charter = campaign.load_charter(Path(sys.argv[1]), ROOT)
    state = campaign._state(ROOT, charter)
    completed = [event for event in campaign._events(ROOT, charter) if event["type"] == "completed"]
    if len(completed) != 1:
        raise ValueError("Expected one completed replay block.")
    event = completed[0]
    response = json.loads((state / "steps/0001/response.json").read_text())
    summary, rows = evaluate(response["prefixes"])
    summary["charter_id"] = charter["charter_id"]
    output = state / "summary"
    output.mkdir(exist_ok=True)
    (output / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    with (output / "nbvmno-prefixes.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    client = tracking.recorded_client(ROOT, event["mlflow_tracking_uri"])
    for key, estimate in summary["metrics"].items():
        client.log_metric(event["mlflow_run_id"], f"masked_xrd_forecast.{key}", estimate["mean"])
    client.log_artifacts(event["mlflow_run_id"], str(output), artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
