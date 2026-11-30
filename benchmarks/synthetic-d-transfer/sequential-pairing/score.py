"""Verify completed trajectories and evaluate the frozen two-threshold decision."""

import csv
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from scipy.stats import t

from research_factory import generic_campaign as campaign, tracking
from measurement import shuffle_order
from settings import ARMS, CONTRASTS, HORIZON, INITIAL, LIBRARY_COUNT, MARGIN, START_COUNT

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"


def trajectory_auc(rows, initial, truth, *, shuffle_key=None):
    selected = [row["candidate"] for row in rows]
    if (len(selected) != HORIZON or len(set(selected)) != HORIZON or selected[:INITIAL] != initial
            or any(type(index) is not int or index not in range(len(truth)) for index in selected)):
        raise ValueError("Invalid candidate trace or matched initialization.")
    y = truth[selected]
    best = np.maximum.accumulate(y)
    if (not np.array_equal([row["property"] for row in rows], y)
            or not np.array_equal([row["best"] for row in rows], best)
            or any(row["regret"] is not None for row in rows)):
        raise ValueError("An observation differs from evaluator truth or regret leaked into the worker.")
    if shuffle_key is not None:
        for count in range(INITIAL, HORIZON):
            history = selected[:count]
            expected = [history[index] for index in shuffle_order(*shuffle_key, history)]
            actual = rows[count]["fit"]["shuffle_sources"]
            if expected != actual or any(a == b for a, b in zip(history, actual, strict=True)):
                raise ValueError("Shuffle failed its frozen, observed-only derangement rule.")
    return float(np.mean((truth.max() - best[INITIAL:]) / np.ptp(truth)))


def interval(library_means):
    values = np.asarray(library_means)
    mean = float(values.mean())
    radius = float(t.ppf(0.975, LIBRARY_COUNT - 1) * values.std(ddof=1) / np.sqrt(LIBRARY_COUNT))
    return {"gain": mean, "ci95": [mean - radius, mean + radius]}


def classify(primary, pairing):
    low, high = primary["ci95"]
    if high < MARGIN:
        return "stop_below_practical_margin"
    if low <= MARGIN:
        return "practical_utility_unresolved"
    if pairing["ci95"][0] > 0:
        return "support_practical_utility_and_pairing"
    if pairing["ci95"][1] < 0:
        return "support_practical_utility_with_reverse_pairing_effect"
    return "support_practical_utility_pairing_unresolved"


def evaluate(results, manifest, data):
    starts, truth = data["starts"], data["y"]
    if len(results) != START_COUNT or {result["start_id"] for result in results} != set(range(START_COUNT)):
        raise ValueError("Expected all matched starts exactly once.")
    names = [entry["id"] for entry in manifest["libraries"]]
    if len(set(names)) != LIBRARY_COUNT:
        raise ValueError("Expected eight independent library identifiers.")
    records = []
    for result in sorted(results, key=lambda response: response["start_id"]):
        start = result["start_id"]
        expected = {"completed_trajectories": LIBRARY_COUNT * len(ARMS),
                    "scheduled_slots": LIBRARY_COUNT * len(ARMS) * HORIZON, "physical_measurements": 0}
        if result["observations"] != expected or [block["library"] for block in result["libraries"]] != names:
            raise ValueError("Missing library or unexpected acquisition accounting.")
        for slot, block in enumerate(result["libraries"]):
            initial = starts[slot, start].tolist()
            if block["initial"] != initial or set(block["trajectories"]) != set(ARMS):
                raise ValueError("Missing policy arm or incorrect shared start.")
            auc = {
                arm: trajectory_auc(block["trajectories"][arm], initial, truth[slot],
                                    shuffle_key=(slot, start) if arm == "shuffled_pca" else None)
                for arm in ARMS
            }
            contrasts = {name: auc[control] - auc[test] for name, (control, test) in CONTRASTS.items()}
            records.append({"library": names[slot], "start": start, **{f"auc_{arm}": auc[arm] for arm in ARMS}, **contrasts})
    by_library = {
        library: {name: float(np.mean([row[name] for row in records if row["library"] == library]))
                  for name in CONTRASTS}
        for library in names
    }
    pooled = {name: interval([metrics[name] for metrics in by_library.values()]) for name in CONTRASTS}
    summary = {
        "library_count": LIBRARY_COUNT, "matched_starts_per_library": START_COUNT,
        "initial_slots": len(records) * len(ARMS) * INITIAL,
        "adaptive_slots": len(records) * len(ARMS) * (HORIZON - INITIAL),
        "scheduled_slots": len(records) * len(ARMS) * HORIZON, "physical_measurements": 0,
        "practical_margin": MARGIN, "interval": "paired, equally library-weighted, pointwise 95% Student t (df=7)",
        "dataset_sha256": manifest["dataset_sha256"], "pooled": pooled, "by_library": by_library,
        "decision": classify(pooled["intact_over_composition"], pooled["intact_over_shuffled"]),
    }
    return summary, records


def main():
    charter = campaign.load_charter(Path(sys.argv[1]), ROOT)
    state = campaign._state(ROOT, charter)
    completed = [event for event in campaign._events(ROOT, charter) if event["type"] == "completed"]
    manifest = json.loads((INPUT / "manifest.json").read_text(encoding="utf-8"))
    dataset = INPUT / "fresh-d.npz"
    if hashlib.sha256(dataset.read_bytes()).hexdigest() != manifest["dataset_sha256"]:
        raise ValueError("Evaluator truth differs from the frozen library manifest.")
    results = [
        json.loads((state / "steps" / f"{event['step']:04d}" / "response.json").read_text(encoding="utf-8"))
        for event in completed
    ]
    with np.load(dataset, allow_pickle=False) as data:
        summary, records = evaluate(results, manifest, data)
    summary["charter_id"] = charter["charter_id"]
    output = state / "summary"
    output.mkdir(exist_ok=True)
    (output / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    with (output / "paired-library-starts.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    last = completed[-1]
    client = tracking.recorded_client(ROOT, last["mlflow_tracking_uri"])
    for name, stats in summary["pooled"].items():
        client.log_metric(last["mlflow_run_id"], f"sequential_pairing.{name}.gain", stats["gain"])
        for label, value in zip(("lower95", "upper95"), stats["ci95"], strict=True):
            client.log_metric(last["mlflow_run_id"], f"sequential_pairing.{name}.{label}", value)
    client.set_tag(last["mlflow_run_id"], "sequential_pairing.decision", summary["decision"])
    client.log_artifacts(last["mlflow_run_id"], str(output), artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
