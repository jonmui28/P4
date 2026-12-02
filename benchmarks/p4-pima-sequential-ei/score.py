"""Validate matched trajectories and record a library-weighted campaign result."""

import csv
import json
from pathlib import Path
import sys

import numpy as np
from scipy.stats import t

from research_factory import generic_campaign as campaign, tracking


ROOT = Path(__file__).resolve().parent
ARMS = ("mean_only", "integrated")


def interval(values):
    mean = float(np.mean(values))
    margin = float(t.ppf(0.975, len(values) - 1) * np.std(values, ddof=1) / np.sqrt(len(values)))
    return {"mean": mean, "interval95": [mean - margin, mean + margin]}


def evaluate(blocks, frozen, libraries):
    if sorted(block["start"] for block in blocks) != list(range(8)):
        raise ValueError("Expected all eight matched start blocks.")
    table, diagnostics = [], []
    curve = {name: {arm: [] for arm in ARMS} for name in libraries}
    for block in sorted(blocks, key=lambda item: item["start"]):
        if [row["library"] for row in block["trajectories"]] != libraries:
            raise ValueError("Missing or unexpected library.")
        if block["historical_parity"] is not True or block["zero_variance_parity_pairs"] != len(libraries):
            raise ValueError("Required numerical parity checks did not pass.")
        start = block["start"]
        for row in block["trajectories"]:
            name = row["library"]
            for arm in ARMS:
                path = row["paths"][arm]
                ids, values, errors = map(np.asarray, (path["indices"], path["observed_y"], path["regret_pp"]))
                if len(ids) != 20 or len(set(ids)) != 20 or ids[:10].tolist() != frozen[name][start]["10"]["observed"]:
                    raise ValueError("Trajectories must share the ordered start and select unique candidates.")
                np.testing.assert_allclose(errors, 100 * (row["optimum"] - np.maximum.accumulate(values)[9:]) / row["scale"])
                if len(errors) != 11 or np.min(errors) < -1e-10:
                    raise ValueError("Invalid regret sequence.")
                curve[name][arm].append(errors)
                table.extend({"library": name, "start": start, "arm": arm, "measurements": count,
                              "candidate_id": int(ids[count - 1]), "observed_y": float(values[count - 1]),
                              "best_so_far_regret_pp": float(errors[count - 10])} for count in range(10, 21))
            if len(row["diagnostics"]) != 10:
                raise ValueError("Missing acquisition diagnostics.")
            for entry in row["diagnostics"]:
                n = entry["n"]
                mean_choice = row["paths"]["mean_only"]["indices"][n]
                integrated_choice = row["paths"]["integrated"]["indices"][n]
                diagnostics.append({"library": name, "start": start, "measurement": n + 1, **entry,
                                    "mean_arm_choice": mean_choice, "integrated_arm_choice": integrated_choice})
    means = {name: {arm: np.mean(trajectories, axis=0) for arm, trajectories in arms.items()}
             for name, arms in curve.items()}
    paths = {arm: np.array([means[name][arm] for name in libraries]) for arm in ARMS}
    gain = paths["mean_only"] - paths["integrated"]
    endpoints = [{"library": name, **{f"{arm}_regret_pp": float(paths[arm][index, -1]) for arm in ARMS},
                  "integrated_gain_pp": float(gain[index, -1])} for index, name in enumerate(libraries)]
    frames = [{"measurements": count, **{arm: interval(paths[arm][:, index]) for arm in ARMS},
               "integrated_gain_pp": interval(gain[:, index])} for index, count in enumerate(range(10, 21))]
    diagnostics_summary = {
        "choice_changes_across_arms": sum(d["mean_arm_choice"] != d["integrated_arm_choice"] for d in diagnostics),
        "choice_changes_on_integrated_history": sum(d["local_mean_choice"] != d["integrated_arm_choice"] for d in diagnostics),
        "first_choices_changed": sum(d["measurement"] == 11 and d["mean_arm_choice"] != d["integrated_arm_choice"] for d in diagnostics),
        "refined_quadrature_calls": sum(d["quadrature_order"] == 61 for d in diagnostics),
        "quadrature_disagreements": sum(d["quadrature_check_choice"] != d["integrated_arm_choice"] for d in diagnostics),
        "material_quadrature_disagreements": sum(d["quadrature_score_loss_at_check_choice"] > 0.002 for d in diagnostics),
        "max_quadrature_choice_gap": max(d["quadrature_score_loss_at_check_choice"] for d in diagnostics),
    }
    result = {"question": "Does integrating the frozen latent distribution improve sequential PIMA BO?",
              "measurements": {"blocks": len(blocks), "libraries": len(libraries), "pairs": len(blocks) * len(libraries),
                               "trajectories": 2 * len(blocks) * len(libraries), "adaptive_simulated_slots": 2 * len(diagnostics),
                               "total_simulated_slots": 4 * len(diagnostics), "physical_measurements": 0},
              "endpoint": frames[-1], "per_library_endpoint": endpoints, "regret_curve": frames,
              "diagnostics": diagnostics_summary, "worker_environment": blocks[0]["worker_environment"]}
    return result, table, diagnostics


def main():
    charter = campaign.load_charter(Path(sys.argv[1]), ROOT)
    state = campaign._state(ROOT, charter)
    completed = [event for event in campaign._events(ROOT, charter) if event["type"] == "completed"]
    blocks = [json.loads((state / "steps" / f"{event['step']:04d}" / "response.json").read_bytes()) for event in completed]
    source = ROOT / "runs/input"
    frozen = json.loads((source / "replay-rows.json").read_bytes())["validation"]
    libraries = [row["id"] for row in json.loads((source / "validation-manifest.json").read_bytes())["libraries"]]
    result, table, diagnostics = evaluate(blocks, frozen, libraries)
    output = state / "summary"
    output.mkdir(exist_ok=True)
    (output / "summary.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    for name, rows in (("regret-trajectories.csv", table), ("acquisition-diagnostics.csv", diagnostics)):
        with (output / name).open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    last = completed[-1]
    client = tracking.recorded_client(ROOT, last["mlflow_tracking_uri"])
    for frame in result["regret_curve"]:
        for metric in (*ARMS, "integrated_gain_pp"):
            client.log_metric(last["mlflow_run_id"], f"pima_sequential.{metric}", frame[metric]["mean"], step=frame["measurements"])
    for metric, value in result["diagnostics"].items():
        client.log_metric(last["mlflow_run_id"], f"pima_sequential.{metric}", value)
    client.log_artifacts(last["mlflow_run_id"], str(output), artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
