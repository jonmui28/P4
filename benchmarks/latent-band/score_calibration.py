"""Score all eight approved calibration blocks on the worker."""

import csv
import json
from pathlib import Path
from statistics import mean, median
import sys

from research_factory import generic_campaign as campaign, tracking

from p4_latent_band import ARM_NAMES, DEVELOPMENT_SEEDS


def main():
    path = Path(sys.argv[1])
    root = Path(__file__).resolve().parent
    charter = campaign.load_charter(path, root)
    state = campaign._state(root, charter)
    completed = [event for event in campaign._events(root, charter) if event["type"] == "completed"]
    if len(completed) != len(DEVELOPMENT_SEEDS):
        raise ValueError("Calibration scoring requires all eight development seed blocks.")

    rows = []
    for seed, event in zip(DEVELOPMENT_SEEDS, completed, strict=True):
        step = state / "steps" / f'{event["step"]:04d}'
        request = json.loads((step / "request.json").read_text(encoding="utf-8"))
        response = json.loads((step / "response.json").read_text(encoding="utf-8"))
        observations = response["observations"]
        if request["inputs"]["seed"] != seed or (observations["acquisition_slots"],
                observations["property_readings"], observations["spectral_readings"]) != (60, 60, 52):
            raise ValueError(f"Unexpected calibration schedule or budget for seed {seed}.")
        prediction = response["band_prediction"]
        rows.append({"seed": seed, **observations,
                     **{key: prediction[key] for key in ("band_fraction", "contains_maximizer", "field_r2",
                                                          "band_recall", "geometry_passes", "prediction_passes")},
                     **{f"{arm}_first_optimum_step": response["arms"][arm]["first_optimum_step"] for arm in ARM_NAMES}})

    metrics = ("composition_regret", "paired_oracle_regret", "randomized_oracle_regret",
               "paired_oracle_benefit", "paired_vs_randomized")
    means = {name: mean(row[name] for row in rows) for name in metrics}
    baseline_median = median(row["composition_regret"] for row in rows)
    baseline_final_count = sum(row["composition_final_regret"] >= 0.05 for row in rows)
    prediction_count = sum(row["band_prediction_ok"] for row in rows)
    oracle_positive_count = sum(row["paired_oracle_benefit"] > 0 for row in rows)
    gates = {
        "baseline_headroom": baseline_median >= 0.12 and baseline_final_count >= 6,
        "structural_support": prediction_count >= 6,
        "oracle_utility": (means["paired_oracle_benefit"] >= 0.035
                           and means["paired_vs_randomized"] >= 0.035 and oracle_positive_count >= 6),
    }
    summary = {
        "charter_id": charter["charter_id"], "measurements": len(rows), "phase": "latent-band development calibration",
        "acquisition_slots": 480, "property_readings": 480, "spectral_readings": 416,
        "simulated_measurement_events": 896, "physical_measurements": 0, "holdback_slots": 0,
        "learned_xrd_slots": 0, "means": means, "seed_results": rows,
        "gate_inputs": {"baseline_median_trajectory_regret": baseline_median,
                        "baseline_final_regret_at_least_0_05_count": baseline_final_count,
                        "structural_support_count": prediction_count, "paired_oracle_wins_over_baseline": oracle_positive_count},
        "gates": gates, "qualified_for_learned_evaluation": all(gates.values()),
    }
    destination = state / "summary"
    destination.mkdir(exist_ok=True)
    (destination / "summary.json").write_text(json.dumps(summary, allow_nan=False, indent=2) + "\n",
                                              encoding="utf-8")
    with (destination / "seed-results.csv").open("w", encoding="utf-8", newline="") as handle:
        table = csv.DictWriter(handle, fieldnames=list(rows[0]))
        table.writeheader()
        table.writerows(rows)
    last = completed[-1]
    client = tracking.recorded_client(root, last["mlflow_tracking_uri"])
    for key, value in means.items():
        client.log_metric(last["mlflow_run_id"], f"calibration.mean.{key}", value)
    for key, value in gates.items():
        client.log_metric(last["mlflow_run_id"], f"calibration.gate.{key}", int(value))
    client.log_artifacts(last["mlflow_run_id"], str(destination), artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
