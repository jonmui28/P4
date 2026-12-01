"""Score archived candidate XRD after fitting and summarize paired effects."""

import csv
import json
from pathlib import Path
import sys

import numpy as np
from scipy.linalg import solve_triangular
from scipy.spatial.distance import cdist
from scipy.stats import t
from threadpoolctl import threadpool_limits

from research_factory import generic_campaign as campaign, tracking
from data import CHECKPOINTS, NB_NAME, ROOT, START_COUNT, load_libraries
from measurement import BATCH_SIZE, objectives, spectral_features
from ei_reference import reference_ei
from sd_policy import PropertyModel, SIMPLEX, matern


METRICS = ("regret", "top_decile_recall", "best_mean_rank")


def forecasts(block, library, phase):
    saved = block["sealed"]
    eligible = np.setdiff1d(np.arange(len(library.x)), block["history"])
    query = (library.x[eligible] @ SIMPLEX - np.asarray(saved["center"])) / saved["scale"]
    base = PropertyModel(**{key: np.asarray(value) if isinstance(value, list) else value
                           for key, value in saved["base"].items()})
    incumbent = saved["incumbent"]
    mean, _, ei = base.acquisition(query, incumbent)
    arms = {"composition": (mean, ei)}
    feeds = {"spectral": library.spectra}
    if phase is not None:
        feeds["phase"] = phase
    if feeds.keys() != saved["additive"].keys():
        raise ValueError("Expected saved covariance fits for the frozen comparison.")
    comp = matern(cdist(query, base.training), base.length)
    for name, features in feeds.items():
        fit = saved["additive"][name]
        if fit["weight"] == 0:
            arms[name] = arms["composition"]
            continue
        train_features = features[block["history"]]
        query_features = features[eligible]
        if name == "spectral":
            train_features = spectral_features(train_features)
            query_features = spectral_features(query_features)
        structure = matern(cdist(query_features, train_features) / fit["scale"], fit["spectral_length"])
        cross = comp * (1 - fit["weight"]) + structure * fit["weight"]
        mean = base.location + base.scale * (cross @ np.asarray(fit["coefficients"]))
        solved = solve_triangular(np.asarray(fit["factor"]), cross.T, lower=True)
        std = base.scale * np.sqrt(np.maximum(1 - np.sum(solved**2, axis=0), 0))
        arms[name] = (mean, reference_ei({"mean": mean, "std": std}, incumbent))
    return eligible, arms


def score(block, library, y, phase):
    eligible, arms = forecasts(block, library, phase)
    choices = {key: int(np.argmax(ei)) for key, (_, ei) in arms.items()}
    truth = y[eligible]
    span = float(np.ptp(y))
    if not np.isclose(block["sealed"]["incumbent"], y[block["history"]].max(), atol=1e-12, rtol=0) or span <= 0:
        raise ValueError("Incumbent or outcome range is invalid.")
    true_order = np.lexsort((eligible, -truth))
    top_n = (len(eligible) + 9) // 10
    top = true_order[:top_n]
    row = {"library": block["library"], "start": block["start"], "checkpoint": len(block["history"]),
           "condition": block["condition"], "structural_multiplier": block["structural_multiplier"],
           "target": int(eligible[true_order[0]])}
    for name, (mean, _) in arms.items():
        order = np.lexsort((eligible, -mean))
        choice = choices[name]
        row.update({f"{name}_choice": int(eligible[choice]), f"{name}_regret": float(100 * (truth.max() - truth[choice]) / span),
                    f"{name}_top_decile_recall": float(100 * len(np.intersect1d(top, order[:top_n])) / top_n),
                    f"{name}_best_mean_rank": int(np.flatnonzero(order == true_order[0])[0]) + 1})
        if name != "composition":
            row[f"{name}_weight"] = block["sealed"]["additive"][name]["weight"]
            row[f"{name}_choice_changed"] = int(choice != choices["composition"])
            for metric in METRICS:
                sign = -1 if metric == "top_decile_recall" else 1
                row[f"{name}_gain_{metric}"] = sign * (row[f"composition_{metric}"] - row[f"{name}_{metric}"])
    return row


def effect(values):
    data = np.asarray(values)
    mean = float(data.mean())
    radius = float(t.ppf(0.975, len(data) - 1) * data.std(ddof=1) / np.sqrt(len(data)))
    return {"mean": mean, "ci95": [mean - radius, mean + radius]}


def unit_means(rows, field, key):
    ids = sorted({row[key] for row in rows})
    return [float(np.mean([row[field] for row in rows if row[key] == unit])) for unit in ids]


def summarize(rows, unit):
    fields = [key for key in rows[0] if key.endswith(METRICS)]
    names = ("spectral", "phase") if unit == "library" else ("spectral",)
    return {"prefixes": len(rows), "units": len({row[unit] for row in rows}),
            "metrics": {key: effect(unit_means(rows, key, unit)) for key in fields},
            "additive": {name: {"nonzero_weight": sum(r[f"{name}_weight"] > 0 for r in rows),
                                 "changed_choice": sum(r[f"{name}_choice_changed"] for r in rows)} for name in names}}


def evaluate(responses, libraries, seeds, histories):
    batches = START_COUNT // BATCH_SIZE
    if len(responses) != batches or {block["batch"] for block in responses} != set(range(batches)):
        raise ValueError("Expected every frozen replay block exactly once.")
    variants = {name: objectives(lib, seeds.get(name)) for name, lib in libraries.items()}
    expected = {(start, name, n, condition) for start in range(START_COUNT) for name in histories[str(start)]
                for n in CHECKPOINTS for condition in variants[name][0]}
    rows = {key: [] for key in ("measured", "zero", "balanced", "original")}
    for response in responses:
        if response["observations"] != {"prefix_cases": len(response["blocks"]), "physical_measurements": 0, "new_acquisitions": 0}:
            raise ValueError("Invalid archive accounting.")
        for block in response["blocks"]:
            start, name, n, condition = block["start"], block["library"], len(block["history"]), block["condition"]
            expected.remove((start, name, n, condition))
            if start // BATCH_SIZE != response["batch"] or block["history"] != histories[str(start)][name][:n]:
                raise ValueError("Saved history differs from P4 #28.")
            values, phase, scales = variants[name]
            if block["structural_multiplier"] != scales.get(condition) or (condition == "measured") != (name == NB_NAME):
                raise ValueError("Structural intervention differs from the frozen labels.")
            rows[condition].append(score(block, libraries[name], values[condition], phase))
    if expected or {key: len(group) for key, group in rows.items()} != {"measured": 48, "zero": 192, "balanced": 192, "original": 192}:
        raise ValueError("Unexpected cohort counts.")
    result = {}
    for condition, group in rows.items():
        unit = "start" if condition == "measured" else "library"
        result[condition] = summarize(group, unit)
        result[condition]["by_checkpoint"] = {str(n): summarize([r for r in group if r["checkpoint"] == n], unit) for n in CHECKPOINTS}
    dose = {}
    for condition in ("balanced", "original"):
        dose[condition] = {}
        for name in ("spectral", "phase"):
            for metric in METRICS:
                key = f"{name}_gain_{metric}"
                high = unit_means(rows[condition], key, "library")
                zero = unit_means(rows["zero"], key, "library")
                dose[condition][key] = effect(np.subtract(high, zero))
    metrics = {f"{cond}.{key}": value for cond, result in result.items() for key, value in result["metrics"].items()}
    metrics.update({f"dose.{cond}.{key}": value for cond, effects in dose.items() for key, value in effects.items()})
    return {"conditions": result, "gain_over_zero_strength": dose, "metrics": metrics,
            "new_acquisitions": 0, "physical_measurements": 0, "metric_prefix": "actual_xrd_additive",
            "comparison_csv": "measured-prefixes.csv"}, rows


def main():
    charter = campaign.load_charter(Path(sys.argv[1]), ROOT)
    state = campaign._state(ROOT, charter)
    completed = [event for event in campaign._events(ROOT, charter) if event["type"] == "completed"]
    responses = [json.loads((state / "steps" / f"{event['step']:04d}" / "response.json").read_text()) for event in completed]
    with threadpool_limits(limits=1):
        summary, rows = evaluate(responses, *load_libraries())
    summary["charter_id"] = charter["charter_id"]
    output = state / "summary"
    output.mkdir(exist_ok=True)
    (output / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    for key, group in rows.items():
        with (output / f"{key}-prefixes.csv").open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(group[0]))
            writer.writeheader()
            writer.writerows(group)
    event = completed[-1]
    client = tracking.recorded_client(ROOT, event["mlflow_tracking_uri"])
    for key, value in summary["metrics"].items():
        client.log_metric(event["mlflow_run_id"], f"actual_xrd_additive.{key}", value["mean"])
    client.log_artifacts(event["mlflow_run_id"], str(output), artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
