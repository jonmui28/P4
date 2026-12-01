"""Score complete trajectories against the frozen independent Synthetic D fixtures."""

import csv
import hashlib
import json
from pathlib import Path
from shutil import copyfile
import sys

import numpy as np
from scipy.stats import t

from research_factory import generic_campaign as campaign, tracking
from fixture import OUTPUT, ROOT
from settings import ARMS, CONTRASTS, HORIZON, INITIAL, LIBRARY_COUNT, MARGIN_PP, START_COUNT

CHECKPOINTS = (20, 40, 60)
TUNING_FIELDS = ("at_noise_floor", "at_noise_ceiling", "at_length_floor", "at_length_ceiling")


def scores(rows, initial, truth):
    chosen = [row["candidate"] for row in rows]
    if (len(chosen) != HORIZON or len(set(chosen)) != HORIZON or chosen[:INITIAL] != initial
            or any(type(index) is not int or not 0 <= index < len(truth) for index in chosen)):
        raise ValueError("Invalid trajectory or shared start.")
    acquired = truth[chosen]
    best = np.maximum.accumulate(acquired)
    if (not np.array_equal([row["property"] for row in rows], acquired)
            or not np.array_equal([row["best"] for row in rows], best)
            or any(row["regret"] is not None for row in rows)):
        raise ValueError("Trajectory published a value inconsistent with measured data.")
    regret = 100*(truth.max()-best)/np.ptp(truth)
    return {"auc": float(np.mean(regret[INITIAL:])),
            **{str(n): float(regret[n-1]) for n in CHECKPOINTS}}


def interval(values):
    values = np.asarray(values)
    mean = float(values.mean())
    radius = float(t.ppf(0.975, LIBRARY_COUNT-1) * values.std(ddof=1) / np.sqrt(LIBRARY_COUNT))
    return {"mean": mean, "ci95": [mean-radius, mean+radius], "libraries": LIBRARY_COUNT}


def judge(stats, threshold):
    low, high = stats["ci95"]
    if low > threshold:
        return "cleared"
    if high < threshold:
        return "below_threshold"
    return "inconclusive"


def evaluate(results, manifest, data):
    starts, truth = data["starts"], data["y"]
    if len(results) != START_COUNT or {r["start_id"] for r in results} != set(range(START_COUNT)):
        raise ValueError("Expected every matched start exactly once.")
    names = [row["id"] for row in manifest["libraries"]]
    if len(set(names)) != LIBRARY_COUNT:
        raise ValueError("Incorrect number of independent libraries.")
    expected = {"completed_trajectories": LIBRARY_COUNT*len(ARMS),
                "scheduled_slots": LIBRARY_COUNT*len(ARMS)*HORIZON, "physical_measurements": 0}
    records = []
    counts = {arm: {key: 0 for key in TUNING_FIELDS} for arm in ("matern_mean", "matern_integrated")}
    changed = 0
    for result in sorted(results, key=lambda row: row["start_id"]):
        start = result["start_id"]
        if result["observations"] != expected or [b["library"] for b in result["libraries"]] != names:
            raise ValueError("Wrong library order or acquisition accounting.")
        for slot, block in enumerate(result["libraries"]):
            initial = starts[slot, start].tolist()
            arms = block["trajectories"]
            if block["initial"] != initial or set(arms) != set(ARMS):
                raise ValueError("Wrong set of policies or shared initial observations.")
            row = {"library": names[slot], "start": start}
            for arm, trajectory in arms.items():
                arm_scores = scores(trajectory, initial, truth[slot])
                row.update({f"{key}_{arm}": value for key, value in arm_scores.items()})
                if arm in counts:
                    for n, choice in enumerate(trajectory[INITIAL:], INITIAL):
                        fit = choice["prediction"]["fit"]
                        for key in TUNING_FIELDS:
                            if type(fit[key]) is not bool:
                                raise ValueError("Missing grid diagnostic.")
                            counts[arm][key] += fit[key]
                        mean_choice = fit["mean_choice_on_same_history"]
                        if mean_choice in {before["candidate"] for before in trajectory[:n]}:
                            raise ValueError("Ineligible matched mean selection.")
                        if arm == "matern_integrated":
                            changed += choice["candidate"] != mean_choice
                        elif choice["candidate"] != mean_choice:
                            raise ValueError("Mean-only policy choice differs from its mean acquisition.")
            records.append(row)
    outcomes = {}
    for point in ("auc", *(str(n) for n in CHECKPOINTS)):
        library_means = {
            arm: np.array([np.mean([r[f"{point}_{arm}"] for r in records if r["library"] == name])
                           for name in names]) for arm in ARMS}
        outcomes[point] = {
            "regret": {arm: interval(values) for arm, values in library_means.items()},
            "contrasts": {key: interval(library_means[baseline]-library_means[test])
                          for key, (baseline, test) in CONTRASTS.items()},
            "by_library": {name: {arm: float(values[i]) for arm, values in library_means.items()}
                           for i, name in enumerate(names)},
        }
    contrast = outcomes["auc"]["contrasts"]
    gates = {name: judge(row, MARGIN_PP if name.endswith("_over_composition") else 0)
             for name, row in contrast.items() if name != "fixed_over_composition"}
    mean_passes = all(gates[key] == "cleared" for key in ("mean_over_composition", "mean_over_fixed"))
    integrated_passes = all(gates[key] == "cleared" for key in
                           ("integrated_over_composition", "integrated_over_fixed", "integrated_over_mean"))
    summary = {
        "library_count": LIBRARY_COUNT, "matched_starts_per_library": START_COUNT,
        "completed_trajectories": len(records)*len(ARMS),
        "scheduled_slots": len(records)*len(ARMS)*HORIZON,
        "initial_slots": len(records)*len(ARMS)*INITIAL,
        "adaptive_slots": len(records)*len(ARMS)*(HORIZON-INITIAL), "physical_measurements": 0,
        "dataset_sha256": manifest["dataset_sha256"], "acceptance_checks": len(manifest["attempts"]),
        "parity": manifest["parity"], "tuning_counts": counts, "integrated_same_history_changes": changed,
        "practical_margin_pp": MARGIN_PP, "results": outcomes, "gates": gates,
        "mean_supported": mean_passes, "integrated_supported": integrated_passes,
        "comparison_csv": "paired-library-starts.csv", "metric_prefix": "sequential_structure",
        "metrics": {**{f"auc_{arm}": value for arm, value in outcomes["auc"]["regret"].items()}, **contrast},
    }
    return summary, records


def main():
    charter = campaign.load_charter(Path(sys.argv[1]), ROOT)
    state = campaign._state(ROOT, charter)
    events = [event for event in campaign._events(ROOT, charter) if event["type"]=="completed"]
    manifest_path = OUTPUT / "manifest.json"
    dataset = OUTPUT / "fresh-d.npz"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if hashlib.sha256(dataset.read_bytes()).hexdigest() != manifest["dataset_sha256"]:
        raise ValueError("Archived scoring truth differs from the frozen manifest.")
    results = [json.loads((state/"steps"/f"{event['step']:04d}"/"response.json").read_text(encoding="utf-8"))
               for event in events]
    with np.load(dataset, allow_pickle=False) as data:
        summary, rows = evaluate(results, manifest, data)
    summary["charter_id"] = charter["charter_id"]
    output = state/"summary"
    output.mkdir(exist_ok=True)
    (output/"summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    with (output/summary["comparison_csv"]).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    copyfile(manifest_path, output/"library-manifest.json")
    copyfile(dataset, output/"fresh-d.npz")
    last = events[-1]
    client = tracking.recorded_client(ROOT, last["mlflow_tracking_uri"])
    for name, value in summary["metrics"].items():
        client.log_metric(last["mlflow_run_id"], f"sequential_structure.{name}", value["mean"])
    client.log_artifacts(last["mlflow_run_id"], str(output), artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
