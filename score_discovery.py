"""Score the completed P4 discovery campaign on the compute node."""

import csv
import json
import sys
from pathlib import Path
from statistics import mean, stdev

from research_factory import generic_campaign as campaign, tracking

from p4_benchmark import DISCOVERY_SEEDS, MODEL_NAMES


def descriptive(values):
    return {"mean": mean(values), "sample_sd": stdev(values), "min": min(values), "max": max(values)}


def main():
    path = Path(sys.argv[1])
    root = Path(__file__).resolve().parent
    charter = campaign.load_charter(path, root)
    state = campaign._state(root, charter)
    completed = [event for event in campaign._events(root, charter) if event["type"] == "completed"]
    if len(completed) != len(DISCOVERY_SEEDS):
        raise ValueError("Scoring requires all six planned discovery blocks.")
    rows = []
    diagnostic = {arm: [] for arm in MODEL_NAMES}
    for expected_seed, event in zip(DISCOVERY_SEEDS, completed, strict=True):
        directory = state / "steps" / f'{event["step"]:04d}'
        request = json.loads((directory / "request.json").read_text(encoding="utf-8"))
        response = json.loads((directory / "response.json").read_text(encoding="utf-8"))
        values = response["observations"]
        if request["inputs"]["seed"] != expected_seed or values["acquisition_slots"] != 60:
            raise ValueError("Run order or evaluated slot count differs from the discovery plan.")
        row = {"seed": expected_seed, **values}
        for arm in MODEL_NAMES:
            outcome = response["arms"][arm]
            row[f"{arm}_best_y"] = outcome["best_y"]
            diagnostic[arm].append(outcome)
        rows.append(row)
    keys = ("baseline_regret", "paired_regret", "randomized_regret", "paired_benefit",
            "randomized_benefit", "paired_vs_randomized")
    stats = {key: descriptive([row[key] for row in rows]) for key in keys}
    gate = {
        "provisional_only": True,
        "paired_mean_at_least_0_03": stats["paired_benefit"]["mean"] >= 0.03,
        "paired_positive_seeds": sum(row["paired_benefit"] > 0 for row in rows),
        "absolute_randomized_mean_at_most_0_03": abs(stats["randomized_benefit"]["mean"]) <= 0.03,
    }
    gate["passes_numerical_screen"] = (gate["paired_mean_at_least_0_03"] and gate["paired_positive_seeds"] >= 4
                                       and gate["absolute_randomized_mean_at_most_0_03"])
    diagnostics = {}
    for arm, outcomes in diagnostic.items():
        adaptive = [r for item in outcomes for r in item["trajectory"][6:]]
        diagnostics[arm] = {
            "exact_optimum_hits": sum(item["final_regret"] == 0 for item in outcomes),
            "mean_absolute_prediction_error": mean(abs(row["prediction_error"]) for row in adaptive),
            "mean_reported_prediction_std": mean(row["predicted_std"] for row in adaptive),
            "mean_final_regret": mean(item["final_regret"] for item in outcomes),
            "mean_final_coverage_distance_p50": mean(
                item["coverage"]["nearest_acquired_composition_distance_p10_p50_p90"][1] for item in outcomes),
            "mean_best_y_by_step": [mean(item["trajectory"][i]["best_so_far"] for item in outcomes) for i in range(20)],
        }
        if arm != "composition_only":
            diagnostics[arm]["mean_spectral_prediction_rmse"] = mean(
                row["spectral_prediction_rmse"] for row in adaptive)
    summary = {"charter_id": charter["charter_id"], "measurements": len(rows), "acquisition_slots": 360,
               "physical_measurements": 0, "holdback_slots": 0, "statistics": stats,
               "seed_results": rows, "arm_diagnostics": diagnostics, "holdback_screen": gate}
    destination = state / "summary"
    destination.mkdir(exist_ok=True)
    (destination / "summary.json").write_text(json.dumps(summary, allow_nan=False, indent=2) + "\n", encoding="utf-8")
    with (destination / "seed-results.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    event = completed[-1]
    client = tracking.recorded_client(root, event["mlflow_tracking_uri"])
    for key, stat in stats.items():
        client.log_metric(event["mlflow_run_id"], f"discovery.mean.{key}", stat["mean"])
    client.log_metric(event["mlflow_run_id"], "discovery.acquisition_slots", 360)
    client.log_artifacts(event["mlflow_run_id"], str(destination), artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
