"""Score sealed replay arms against the archived labels and phase controls."""

import csv
import json
from pathlib import Path
import sys

import numpy as np
from scipy.stats import t
from threadpoolctl import threadpool_limits

from research_factory import generic_campaign as campaign, tracking
from data import CHECKPOINTS, INPUT, NB_NAME, ROOT, START_COUNT, load_libraries
from measurement import RATIOS, weighted
from phase_diagnostics import DIRECTIONS, phase_errors
from sd_policy import PropertyModel, Representation


KERNELS = ("shared", "separate")
SOURCES = ("ridge", "actual")
ARMS = ("composition", *(f"{kernel}_{source}" for kernel in KERNELS for source in SOURCES))
ENDPOINTS = ("regret", "mean_rank", "ei_rank")


def rank(scores, eligible, candidate):
    return int(np.flatnonzero(eligible[np.lexsort((eligible, -scores))] == candidate)[0]) + 1


def restore(fields):
    return PropertyModel(**{key: np.asarray(value) if isinstance(value, list) else value
                           for key, value in fields.items()})


def score_prefix(library, sealed, archived, phase=None):
    eligible = np.asarray(sealed["eligible"])
    query = np.asarray(sealed["composition"])
    ridge = np.asarray(sealed["ridge_scores"])
    representation = Representation("pca", np.asarray(sealed["pca"]["origin"]), np.asarray(sealed["pca"]["basis"]))
    location, scale = np.asarray(sealed["pca_location"]), sealed["pca_scale"]

    def project(scans):
        return (representation.encode(scans) - location) / scale

    actual = project(library.spectra[eligible])
    models = {key: restore(value) for key, value in sealed["models"].items()}
    ratios = {"shared": 1, "separate": sealed["ratio"]}
    incumbent = sealed["incumbent"]
    forecasts = {"composition": models["composition"].acquisition(query, incumbent)}
    for kernel in KERNELS:
        for source, features in (("ridge", ridge), ("actual", actual)):
            forecasts[f"{kernel}_{source}"] = models[kernel].acquisition(weighted(query, features, ratios[kernel]), incumbent)
    choices = {key: int(eligible[np.argmax(ei)]) for key, (_, _, ei) in forecasts.items()}
    if any(choices[arm] != choice for arm, choice in sealed["choices"].items()):
        raise ValueError("A sealed deployable choice did not reproduce.")

    values = library.y[eligible]
    span = float(np.ptp(library.y))
    if span <= 0:
        raise ValueError("Archived property range must be positive.")
    target_index = int(np.argmax(values))
    target = int(eligible[target_index])
    result = {"ratio": sealed["ratio"], "nll_gain": sealed["nll"][4] - min(sealed["nll"]),
              "best_eligible": target, "global_best_eligible": int(library.y[target] == library.y.max())}
    for key, (mean, std, ei) in forecasts.items():
        choice = choices[key]
        index = int(np.searchsorted(eligible, choice))
        result.update({
            f"{key}_regret": float(100 * (values[target_index] - values[index]) / span),
            f"{key}_mean_rank": rank(mean, eligible, target),
            f"{key}_ei_rank": rank(ei, eligible, target),
            f"{key}_choice": choice,
            f"{key}_choice_property_rank": rank(values, eligible, choice),
            f"{key}_choice_mean": float(mean[index]),
            f"{key}_choice_std": float(std[index]),
            f"{key}_choice_ei": float(ei[index]),
            f"{key}_target_mean": float(mean[target_index]),
            f"{key}_target_std": float(std[target_index]),
            f"{key}_target_ei": float(ei[target_index]),
            f"{key}_best_eligible_hit": int(values[index] == values[target_index]),
            f"{key}_global_hit": int(values[index] == library.y.max()),
        })
    for key, reference in (("shared_ridge", "ridge"), ("shared_actual", "oracle")):
        for metric in (*ENDPOINTS, "choice", "best_eligible_hit", "global_hit"):
            if not np.isclose(result[f"{key}_{metric}"], float(archived[f"{reference}_{metric}"]), atol=1e-10, rtol=0):
                raise ValueError(f"Shared {reference} {metric} differs from P4 #28.")
    if not np.isclose(np.sqrt(np.mean((ridge - actual) ** 2)), float(archived["ridge_structure_rmse"]), atol=1e-10, rtol=0):
        raise ValueError("Ridge score RMSE differs from P4 #28.")
    if result["global_best_eligible"] != int(archived["global_best_eligible"]):
        raise ValueError("Global-best eligibility differs from P4 #28.")
    for metric in ENDPOINTS:
        shared = result[f"shared_ridge_{metric}"] - result[f"shared_actual_{metric}"]
        separate = result[f"separate_ridge_{metric}"] - result[f"separate_actual_{metric}"]
        result[f"shared_gain_{metric}"] = shared
        result[f"separate_gain_{metric}"] = separate
        result[f"difference_in_gain_{metric}"] = separate - shared
        for source in SOURCES:
            result[f"{source}_improvement_{metric}"] = result[f"shared_{source}_{metric}"] - result[f"separate_{source}_{metric}"]
    for kernel in KERNELS:
        result[f"{kernel}_source_changes_choice"] = int(choices[f"{kernel}_ridge"] != choices[f"{kernel}_actual"])
    for source in SOURCES:
        result[f"{source}_kernel_changes_choice"] = int(choices[f"shared_{source}"] != choices[f"separate_{source}"])

    phase_rows = []
    if phase is not None:
        alternatives, radii, candidates = phase
        indices = np.searchsorted(eligible, candidates)
        if not np.array_equal(eligible[indices], candidates):
            raise ValueError("Matched phase-control point is absent from the sealed eligible pool.")
        control_query = query[indices]
        control_actual = actual[indices]
        for kernel in KERNELS:
            model, ratio = models[kernel], ratios[kernel]
            base = model.acquisition(weighted(control_query, control_actual, ratio), incumbent)[0]
            for direction in DIRECTIONS:
                spectra, exact = alternatives[direction, 1]
                alternative = project(spectra[candidates])
                mean = model.acquisition(weighted(control_query, alternative, ratio), incumbent)[0]
                for candidate, predicted in zip(candidates, 100 * (mean - base) / span, strict=True):
                    phase_rows.append({"candidate": int(candidate), "radius": float(radii[candidate]),
                                       "kernel": kernel, "direction": direction,
                                       "exact_change": float(exact[candidate]), "predicted_change": float(predicted)})
    return result, phase_rows


def paired_stats(rows, field, unit):
    groups = sorted({row[unit] for row in rows})
    values = np.array([np.mean([row[field] for row in rows if row[unit] == group]) for group in groups])
    mean = float(values.mean())
    radius = float(t.ppf(0.975, len(values) - 1) * values.std(ddof=1) / np.sqrt(len(values)))
    return {"mean": mean, "ci95": [mean - radius, mean + radius]}


def summarize(rows, unit):
    contrasts = ("shared_gain", "separate_gain", "difference_in_gain", "actual_improvement", "ridge_improvement")
    fields = [f"{item}_{metric}" for item in (*ARMS, *contrasts) for metric in ENDPOINTS]
    fields += [key for key in rows[0] if key.endswith("_changes_choice")]
    ratios = {str(value): sum(row["ratio"] == value for row in rows) for value in RATIOS}
    return {"prefixes": len(rows), "units": len({row[unit] for row in rows}), "ratio_counts": ratios,
            "metrics": {field: paired_stats(rows, field, unit) for field in fields}}


def read_reference():
    reference = {}
    for name in ("synthetic", "nbvmno"):
        with (INPUT / f"{name}-prefixes.csv").open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                key = (row["library"], int(row["start"]), int(row["checkpoint"]))
                if key in reference:
                    raise ValueError("Repeated reference prefix.")
                reference[key] = row
    return reference


def select_controls(library, info, histories, name):
    alternatives, radii = phase_errors(library, info)
    # Select the extremes once per library among candidates eligible at all frozen prefixes.
    used = {candidate for start in histories.values() for candidate in start.get(name, [])}
    eligible = sorted(set(np.flatnonzero(radii > 0)) - used)
    if not eligible:
        raise ValueError(f"No common eligible phase-control point for {name}.")
    low = min(eligible, key=lambda candidate: (radii[candidate], candidate))
    high = min(eligible, key=lambda candidate: (-radii[candidate], candidate))
    candidates = [low] if radii[low] == radii[high] else [low, high]
    return alternatives, radii, np.asarray(candidates)


def phase_summary(rows):
    result = {}
    for kernel in KERNELS:
        result[kernel] = {}
        for direction in DIRECTIONS:
            selected = [row for row in rows if row["kernel"] == kernel and row["direction"] == direction]
            true, predicted = np.array([[r["exact_change"], r["predicted_change"]] for r in selected]).T
            nonzero = np.abs(true) > 1e-12
            result[kernel][direction] = {
                "rows": len(selected), "exact_zeros": int(np.count_nonzero(~nonzero)),
                "mean_absolute_exact": float(np.abs(true).mean()),
                "mean_absolute_predicted": float(np.abs(predicted).mean()),
                "mean_signed_error": float((predicted - true).mean()),
                "mean_absolute_error": float(np.abs(predicted - true).mean()),
                "sign_agreement": float((np.sign(predicted[nonzero]) == np.sign(true[nonzero])).mean()) if nonzero.any() else None,
            }
    return result


def evaluate(responses, libraries, seeds, histories):
    if len(responses) != START_COUNT or {r["start_id"] for r in responses} != set(range(START_COUNT)):
        raise ValueError("Missing or repeated replay starts.")
    reference = read_reference()
    controls = {name: select_controls(libraries[name], info, histories, name) for name, info in seeds.items()}
    rows = {"synthetic": [], "nbvmno": []}
    phase_rows = []
    for response in sorted(responses, key=lambda row: row["start_id"]):
        start = response["start_id"]
        original = histories[str(start)]
        if response["libraries"].keys() != original.keys():
            raise ValueError("Replay includes a different set of libraries.")
        for name, blocks in response["libraries"].items():
            if [len(sealed["history"]) for sealed in blocks] != list(CHECKPOINTS):
                raise ValueError("Replay checkpoints differ from P4 #28.")
            for sealed in blocks:
                checkpoint = len(sealed["history"])
                if sealed["history"] != original[name][:checkpoint]:
                    raise ValueError("Sealed history differs from P4 #28.")
                eligible = np.setdiff1d(np.arange(len(libraries[name].y)), sealed["history"])
                if not np.array_equal(eligible, sealed["eligible"]):
                    raise ValueError("Sealed eligible pool differs from the archive.")
                key = (name, start, checkpoint)
                base = {"library": name, "start": start, "checkpoint": checkpoint}
                scored, phase = score_prefix(libraries[name], sealed, reference.pop(key), controls.get(name))
                rows["nbvmno" if name == NB_NAME else "synthetic"].append({**base, **scored})
                phase_rows.extend({**base, **item} for item in phase)
    if reference or (len(rows["nbvmno"]), len(rows["synthetic"])) != (48, 192):
        raise ValueError("Replay did not reproduce all 240 reference prefixes.")
    datasets = {}
    for name, group in rows.items():
        unit = "start" if name == "nbvmno" else "library"
        datasets[name] = summarize(group, unit)
        datasets[name]["by_checkpoint"] = {str(n): summarize([row for row in group if row["checkpoint"] == n], unit)
                                             for n in CHECKPOINTS}
    phase = phase_summary(phase_rows)
    metrics = {f"{name}.{key}": value for name, data in datasets.items() for key, value in data["metrics"].items()}
    for kernel, directions in phase.items():
        for direction, result in directions.items():
            for name, value in result.items():
                if value is not None:
                    metrics[f"phase.{kernel}.{direction}.{name}"] = {"mean": value}
    return {"datasets": datasets, "phase": phase, "new_acquisitions": 0, "physical_measurements": 0,
            "shared_scale_reference_reproduced": 240, "ratio_1_nesting_checks": 240,
            "metric_prefix": "property_block_scales", "comparison_csv": "nbvmno-prefixes.csv", "metrics": metrics}, {
                **{f"{name}-prefixes": group for name, group in rows.items()}, "synthetic-phase-controls": phase_rows,
            }


def main():
    charter = campaign.load_charter(Path(sys.argv[1]), ROOT)
    state = campaign._state(ROOT, charter)
    completed = [event for event in campaign._events(ROOT, charter) if event["type"] == "completed"]
    responses = [json.loads((state / "steps" / f"{event['step']:04d}" / "response.json").read_text()) for event in completed]
    with threadpool_limits(limits=1):
        summary, tables = evaluate(responses, *load_libraries())
    summary["charter_id"] = charter["charter_id"]
    output = state / "summary"
    output.mkdir(exist_ok=True)
    (output / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    for name, rows in tables.items():
        with (output / f"{name}.csv").open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    last = completed[-1]
    client = tracking.recorded_client(ROOT, last["mlflow_tracking_uri"])
    for key, value in summary["metrics"].items():
        client.log_metric(last["mlflow_run_id"], f"property_block_scales.{key}", value["mean"])
    client.log_artifacts(last["mlflow_run_id"], str(output), artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
