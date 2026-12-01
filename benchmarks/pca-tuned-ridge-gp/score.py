"""Score tuned structure forecasts and sealed one-step decisions."""

import csv
import json
from pathlib import Path
import sys

import numpy as np
from scipy.linalg import solve_triangular
from scipy.stats import chi2, t
from threadpoolctl import threadpool_limits

from research_factory import generic_campaign as campaign, tracking
from measurement import ARMS, CHECKPOINTS, FORECASTS, INPUT, KERNELS, LENGTHS, RATIOS, ROOT

CONTRASTS = {f"{kind}_gp_mean_over_cv": (f"{kind}_cv", f"{kind}_gp_mean") for kind in KERNELS}
CONTRASTS.update({f"{kind}_integrated_over_gp_mean": (f"{kind}_gp_mean", f"{kind}_gp_integrated")
                  for kind in KERNELS})
CONTRASTS.update({f"{arm}_over_fixed": ("fixed_ridge", arm) for arm in ARMS if arm != "fixed_ridge"})


def structure_metrics(prediction, truth):
    error = truth - np.asarray(prediction["mean"])
    result = {"rmse": float(np.sqrt(np.mean(error**2)))}
    if "covariance" in prediction:
        factor = np.linalg.cholesky(prediction["covariance"])
        variance = np.asarray(prediction["variance"])
        scaled = solve_triangular(factor, (error / np.sqrt(variance[:, None])).T, lower=True)
        distance = np.sum(scaled**2, axis=0)
        result.update(nlpd=float(np.mean(np.log(2*np.pi) + np.log(factor.diagonal()).sum() +
                                         np.log(variance) + 0.5*distance)),
                      coverage90=float(np.mean(distance <= chi2.ppf(0.9, 2))))
    return result


def score_prefix(row, eligible, scans, y):
    if row["eligible"] != eligible.tolist() or set(row["forecasts"]) != set(FORECASTS):
        raise ValueError("Wrong sealed candidate pool or forecast arms.")
    projected = (scans - row["origin"]) @ np.asarray(row["basis"]).T
    truth = (projected - row["feature_center"]) / row["feature_scale"]
    span = np.ptp(y)
    if span <= 0:
        raise ValueError("Invalid property range.")
    best = y[eligible].max()
    regrets = {}
    for key, choice in row["choices"].items():
        ei = np.asarray(row["ei"][key])
        if ei.shape != eligible.shape or not np.isfinite(ei).all() or choice != eligible[np.argmax(ei)]:
            raise ValueError("Sealed acquisition and selected candidate differ.")
        regrets[key] = float(100 * (best-y[choice]) / span)
    forecast_scores = {key: structure_metrics(value, truth) for key, value in row["forecasts"].items()}
    return regrets, forecast_scores


def describe(values):
    mean = float(np.mean(values))
    radius = float(t.ppf(0.975, len(values)-1) * np.std(values, ddof=1) / np.sqrt(len(values)))
    return {"mean": mean, "ci95": [mean-radius, mean+radius], "libraries": len(values)}


def aggregate(prefixes, names):
    libraries = [[p for p in prefixes if p["library"] == library] for library in names]
    regrets = {arm: np.array([np.mean([p["regrets"][arm] for p in lib]) for lib in libraries])
               for arm in (*ARMS, *(f"{kind}_gp_sensitivity" for kind in KERNELS))}
    forecasts = {}
    for arm in FORECASTS:
        metrics = prefixes[0]["forecast_scores"][arm]
        forecasts[arm] = {key: describe([np.mean([p["forecast_scores"][arm][key] for p in lib])
                                         for lib in libraries]) for key in metrics}
    contrasts = {}
    for label, (control, test) in CONTRASTS.items():
        effects = regrets[control] - regrets[test]
        contrasts[label] = {
            "regret_gain": describe(effects),
            "by_library": dict(zip(names, effects.tolist(), strict=True)),
            "changed_choices": sum(p["choices"][control] != p["choices"][test] for p in prefixes),
        }
    sensitivity = {}
    for kind in KERNELS:
        mean, integrated, check = (f"{kind}_gp_{key}" for key in ("mean", "integrated", "sensitivity"))
        sensitivity[kind] = {
            "regret_gain_order15": describe(regrets[mean] - regrets[check]),
            "choice_agreement": sum(p["choices"][integrated] == p["choices"][check] for p in prefixes),
        }
    return {"regrets": {arm: describe(regrets[arm]) for arm in ARMS},
            "structure": forecasts, "contrasts": contrasts, "sensitivity": sensitivity}


def parameter_summary(values, lower, upper):
    q25, median, q75 = np.quantile(values, [0.25, 0.5, 0.75])
    return {"median": float(median), "q25": float(q25), "q75": float(q75),
            "lower_hits": values.count(lower), "upper_hits": values.count(upper)}


def evaluate(responses, data, names):
    if len(responses) != 12 or {r["start_id"] for r in responses} != set(range(12)):
        raise ValueError("Missing or repeated start blocks.")
    prefix_scores, rows = [], []
    spectra, history, properties = (data[key] for key in ("xrd", "histories", "y"))
    for response in sorted(responses, key=lambda r: r["start_id"]):
        start = response["start_id"]
        if [lib["library"] for lib in response["libraries"]] != names:
            raise ValueError("Invalid library order.")
        for slot, library in enumerate(response["libraries"]):
            if [row["checkpoint"] for row in library["checkpoints"]] != list(CHECKPOINTS):
                raise ValueError("Wrong sealed prefix lengths.")
            for row in library["checkpoints"]:
                n = row["checkpoint"]
                eligible = np.setdiff1d(np.arange(spectra.shape[1]), history[slot, start, :n])
                regrets, forecasts = score_prefix(row, eligible, spectra[slot, eligible], properties[slot])
                ids = {"library": names[slot], "start": start, "checkpoint": n}
                prefix_scores.append({**ids, "regrets": regrets, "forecast_scores": forecasts,
                                      "choices": row["choices"], "gp_parity": row["gp_parity"]})
                for arm in ARMS:
                    model = arm.replace("_gp_integrated", "_gp_mean")
                    fit = row["forecasts"][model]
                    dist = forecasts[model]
                    rows.append({**ids, "arm": arm, "candidate": row["choices"][arm], "regret": regrets[arm],
                                 "length": fit["length"], "ratio": fit["ratio"], "structure_rmse": dist["rmse"],
                                 "structure_nlpd": dist.get("nlpd"), "structure_coverage90": dist.get("coverage90")})
    pooled = aggregate(prefix_scores, names)
    if not np.isclose(pooled["regrets"]["fixed_ridge"]["mean"], 40.92471, atol=5.1e-6, rtol=0):
        raise ValueError("Fixed ridge does not reproduce earlier regret.")
    parameters = {}
    for arm in FORECASTS:
        if arm == "fixed_ridge":
            continue
        arm_rows = [row for row in rows if row["arm"] == arm]
        parameters[arm] = {
            "length": parameter_summary([r["length"] for r in arm_rows], LENGTHS[0], LENGTHS[-1]),
            "ratio": parameter_summary([r["ratio"] for r in arm_rows], RATIOS[0], RATIOS[-1]),
        }
    metrics = {f"regret_{arm}": value for arm, value in pooled["regrets"].items()}
    metrics.update({f"structure_{arm}_{key}": value for arm, values in pooled["structure"].items()
                    for key, value in values.items()})
    metrics.update({label: value["regret_gain"] for label, value in pooled["contrasts"].items()})
    return {"library_count": len(names), "forecast_sets": len(prefix_scores), "locked_selections": len(rows),
            "new_acquisitions": 0, "physical_measurements": 0, "metric_prefix": "tuned_structure",
            "mean_parity_max_abs": {kind: max(p["gp_parity"][kind] for p in prefix_scores) for kind in KERNELS},
            **pooled, "metrics": metrics, "parameters": parameters,
            "by_checkpoint": {str(n): aggregate([p for p in prefix_scores if p["checkpoint"] == n], names)
                              for n in CHECKPOINTS}}, rows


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
        client.log_metric(last["mlflow_run_id"], f"tuned_structure.{key}", value["mean"])
    client.log_artifacts(last["mlflow_run_id"], str(output), artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
