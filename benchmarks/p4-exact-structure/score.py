"""Score matched sequential and fixed-history diagnostics on Locust."""

import csv
import json
from pathlib import Path
import sys

import numpy as np
from scipy.stats import t

from measurement import ARMS, HORIZON, INITIAL, LIBRARIES, ORACLES, ROOT, STARTS, eligible, fixture
from research_factory import generic_campaign as campaign, tracking

CONTRASTS = {
    "forecast_over_composition": ("composition", "matern_mean"),
    "exact_pca_over_forecast": ("matern_mean", "exact_pca"),
    "exact_phase_over_exact_pca": ("exact_pca", "exact_phase"),
    "exact_pca_over_composition": ("composition", "exact_pca"),
    "exact_phase_over_composition": ("composition", "exact_phase"),
}


def interval(library_values):
    mean = float(np.mean(library_values))
    radius = float(t.ppf(0.975, LIBRARIES - 1) * np.std(library_values, ddof=1) / np.sqrt(LIBRARIES))
    return {"mean": mean, "ci95": [mean - radius, mean + radius]}


def matched_comparison(values, contrasts):
    """Values have library and matched-start axes, in that order."""
    library_means = {arm: array.mean(axis=1) for arm, array in values.items()}
    return {
        "policies": {arm: interval(means) for arm, means in library_means.items()},
        "contrasts": {
            name: interval(library_means[base] - library_means[test])
            for name, (base, test) in contrasts.items()
        },
    }


def evaluate(data, manifest, truth, starts):
    names = [lib["id"] for lib in manifest["libraries"]]
    if len(set(names)) != LIBRARIES or {block["start"] for block in data} != set(range(STARTS)) or len(data) != STARTS:
        raise ValueError("Expected eight libraries and all twelve starts exactly once.")
    curve = {arm: np.empty((LIBRARIES, STARTS, HORIZON)) for arm in ARMS}
    fixed_regret = {arm: np.empty((LIBRARIES, STARTS, HORIZON - INITIAL)) for arm in ARMS[1:]}
    changes = {arm: 0 for arm in ORACLES}
    diagnostics = {"forecast_rmse": [], "max_fraction_reconstruction_error": [], "feature_distance_rmse": []}
    rows = []
    fixed_rows = []
    for block in sorted(data, key=lambda item: item["start"]):
        start = block["start"]
        if [lib["library"] for lib in block["libraries"]] != names:
            raise ValueError("The replay block has a different library order.")
        for index, lib in enumerate(block["libraries"]):
            y = truth[index]
            scale = 100 / np.ptp(y)
            initial = starts[index, start].tolist()
            if lib["initial"] != initial or set(lib["trajectories"]) != set(ARMS):
                raise ValueError("The block differs from its matched design.")
            for arm, trajectory in lib["trajectories"].items():
                if (len(trajectory) != HORIZON or trajectory[:INITIAL] != initial or len(set(trajectory)) != HORIZON
                        or any(type(candidate) is not int or not 0 <= candidate < len(y) for candidate in trajectory)):
                    raise ValueError("The trajectory contains an invalid start or acquisition.")
                acquired = y[trajectory]
                regret = scale * (y.max() - np.maximum.accumulate(acquired))
                curve[arm][index, start] = regret
                for step, (candidate, value, gap) in enumerate(zip(trajectory, acquired, regret, strict=True), 1):
                    rows.append({"library": names[index], "start": start, "policy": arm, "measurement": step,
                                 "candidate": candidate, "property": value, "best_so_far_regret_pp": gap})
            reference = lib["trajectories"]["matern_mean"]
            if [record["seen"] for record in lib["fixed"]] != list(range(INITIAL, HORIZON)):
                raise ValueError("Missing or disordered fixed histories.")
            for record in lib["fixed"]:
                seen = record["seen"]
                choices = record["choices"]
                candidates = eligible(reference[:seen], len(y))
                if set(choices) != set(ARMS[1:]) or any(choice not in candidates for choice in choices.values()):
                    raise ValueError("The fixed-history policy chose an ineligible candidate.")
                if choices["matern_mean"] != reference[seen]:
                    raise ValueError("The forecast choice changed on its archived history.")
                row = {"library": names[index], "start": start, "seen": seen}
                for arm, candidate in choices.items():
                    regret = scale * (y[candidates].max() - y[candidate])
                    fixed_regret[arm][index, start, seen - INITIAL] = regret
                    row.update({f"{arm}_choice": candidate, f"{arm}_regret_pp": regret})
                for arm in ORACLES:
                    changes[arm] += choices[arm] != choices["matern_mean"]
                for key, values in diagnostics.items():
                    values.append(record[key])
                    row[key] = record[key]
                fixed_rows.append(row)

    terminal = matched_comparison({arm: values[:, :, -1] for arm, values in curve.items()}, CONTRASTS)
    average = matched_comparison({arm: values[:, :, INITIAL:].mean(axis=2) for arm, values in curve.items()}, CONTRASTS)
    fixed_contrasts = {name: pair for name, pair in CONTRASTS.items() if "composition" not in pair}
    fixed = matched_comparison({arm: array.mean(axis=2) for arm, array in fixed_regret.items()}, fixed_contrasts)
    counts = LIBRARIES * STARTS
    return {
        "library_count": LIBRARIES, "matched_starts_per_library": STARTS, "budget_per_trajectory": HORIZON,
        "initial_per_trajectory": INITIAL, "trajectories": counts * len(ARMS),
        "new_trajectories": counts * len(ORACLES), "observation_slots": counts * len(ARMS) * HORIZON,
        "new_trajectory_slots": counts * len(ORACLES) * HORIZON,
        "new_adaptive_selections": counts * len(ORACLES) * (HORIZON - INITIAL),
        "physical_measurements": 0, "fixture_sha256": manifest["dataset_sha256"],
        "primary": terminal, "mean_adaptive_regret": average,
        "curve_pp": {arm: values.mean(axis=(0, 1)).tolist() for arm, values in curve.items()},
        "hits_at_budget": {arm: {"exact": int((values[:, :, -1] == 0).sum()),
                                "within_one_point": int((values[:, :, -1] <= 1).sum())}
                           for arm, values in curve.items()},
        "fixed_history": {**fixed, "count": len(fixed_rows), "choices_changed_against_forecast": changes},
        "features": {"mean_forecast_rmse": float(np.mean(diagnostics["forecast_rmse"])),
                     "max_fraction_reconstruction_error": max(diagnostics["max_fraction_reconstruction_error"]),
                     "mean_feature_distance_rmse": float(np.mean(diagnostics["feature_distance_rmse"]))},
        "metric_prefix": "exact_structure", "metrics": terminal["contrasts"],
    }, rows, fixed_rows


def save_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    charter = campaign.load_charter(Path(sys.argv[1]), ROOT)
    state = campaign._state(ROOT, charter)
    completed = [event for event in campaign._events(ROOT, charter) if event["type"] == "completed"]
    responses = [json.loads((state / "steps" / f"{event['step']:04d}" / "response.json").read_bytes())
                 for event in completed]
    manifest, _, _, truth, starts, _ = fixture()
    summary, trajectories, fixed = evaluate(responses, manifest, truth, starts)
    output = state / "summary"
    output.mkdir(exist_ok=True)
    (output / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    save_csv(output / "sequential-trajectories.csv", trajectories)
    save_csv(output / "fixed-history-decisions.csv", fixed)
    last = completed[-1]
    client = tracking.recorded_client(ROOT, last["mlflow_tracking_uri"])
    for arm, value in summary["primary"]["policies"].items():
        client.log_metric(last["mlflow_run_id"], f"exact_structure.regret20.{arm}", value["mean"])
    for name, value in summary["metrics"].items():
        client.log_metric(last["mlflow_run_id"], f"exact_structure.{name}", value["mean"])
    client.log_artifacts(last["mlflow_run_id"], str(output), artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
