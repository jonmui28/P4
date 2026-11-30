"""Aggregate the four development cells with common-start paired resampling."""

import csv
from collections import defaultdict
import json
from pathlib import Path
import sys

import numpy as np

from research_factory import generic_campaign as campaign, tracking

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
sys.path.insert(0, str(INPUT / "worker"))

from score import CONTRASTS, METRICS, paired_summary, verify_block
from sd_study import ARMS, HORIZON, INITIAL, MODEL_SEEDS, STARTS


def contrasts(result):
    row = {}
    for name, (reference, tested) in CONTRASTS.items():
        for label in MODEL_SEEDS:
            for metric in METRICS:
                gain = result[reference, label][metric] - result[tested, label][metric]
                row[f"{name}.{metric}.{label}"] = gain if metric != "hit" else -gain
    return row


def shared_start_mean(rows):
    return {key: float(np.mean([row[key] for row in rows])) for key in rows[0]}


def evaluate(results, libraries, starts, phases):
    ids = [lib["id"] for lib in libraries]
    data = defaultdict(list)
    arm_values = defaultdict(list)
    rows, swaps = [], []
    counters = defaultdict(int)
    for start, response in zip(STARTS, results, strict=True):
        if response["start_id"] != start or [b["library"] for b in response["libraries"]] != ids:
            raise ValueError(f"Unexpected libraries or start ID in block {start}.")
        observations = response["observations"]
        for key, count in (("scheduled_slots", 4 * len(ARMS) * len(MODEL_SEEDS) * HORIZON),
                           ("computed_slots", 4 * 4 * HORIZON), ("oracle_swaps", 48),
                           ("physical_measurements", 0)):
            if observations[key] != count:
                raise ValueError(f"Unexpected {key} in block {start}.")
            counters[key] += count
        for index, block in enumerate(response["libraries"]):
            library = block["library"]
            if block["initial"] != starts[start].tolist():
                raise ValueError(f"Starting compositions do not match for {library}, block {start}.")
            result = verify_block(block, start)
            means = {f"{arm}.{metric}": float(np.mean([result[arm, label][metric] for label in MODEL_SEEDS]))
                     for arm in ARMS for metric in METRICS}
            effects = contrasts(result)
            data[library].append(effects)
            arm_values[library].append(means)
            phase = phases[index][block["initial"]]
            coverage = np.bincount(np.argmax(phase, axis=1), minlength=3)
            rows.append({"library": library, "start": start,
                         "initial_indices": " ".join(map(str, block["initial"])),
                         "initial_regret": block["trajectories"][0]["rows"][INITIAL - 1]["regret"],
                         **{f"initial_phase_{i+1}_count": int(value) for i, value in enumerate(coverage)},
                         **means, **effects})
            for swap in block["diagnostics"]:
                predicted, oracle = swap["predicted"], swap["oracle"]
                swaps.append({
                    "library": library, "start": start, "method": swap["method"], "model_seed": swap["model_seed"],
                    "checkpoint": swap["checkpoint"], "feature_rmse": swap["feature_rmse"],
                    "choice_changed": int(predicted["candidate"] != oracle["candidate"]),
                    "property_gain": oracle["property"] - predicted["property"],
                    "rank_gain": predicted["rank"] - oracle["rank"],
                    "top10_rmse_gain": predicted["top10_rmse"] - oracle["top10_rmse"],
                })

    def summarize_group(group):
        by_start = [shared_start_mean(row) for row in zip(*(data[key] for key in group), strict=True)]
        pooled_arms = [entry for key in group for entry in arm_values[key]]
        return {"libraries": group, "arm_means": shared_start_mean(pooled_arms), "paired": paired_summary(by_start)}

    summary = {"split": "development", "measurements": len(STARTS), "library_count": len(ids),
               "model_seeds": list(MODEL_SEEDS), "holdback_evaluated": False, **counters,
               "by_library": {key: summarize_group([key]) for key in ids}, "equal_cell": summarize_group(ids)}
    for factor in ("phase_index", "property_index"):
        summary[factor] = {str(i): summarize_group([lib["id"] for lib in libraries if lib[factor] == i])
                           for i in (1, 2)}
    return summary, rows, swaps


def csv_table(path, rows):
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def main():
    charter = campaign.load_charter(Path(sys.argv[1]), ROOT)
    state = campaign._state(ROOT, charter)
    events = [event for event in campaign._events(ROOT, charter) if event["type"] == "completed"]
    meta = json.loads((INPUT / "manifest.json").read_text(encoding="utf-8"))
    results = [json.loads((state / "steps" / f"{event['step']:04d}" / "response.json").read_text(encoding="utf-8"))
               for event in events]
    with np.load(INPUT / "development.npz", allow_pickle=False) as fixtures:
        summary, rows, swaps = evaluate(results, meta["libraries"], fixtures["starts"], fixtures["phase_fractions"])
    summary["charter_id"] = charter["charter_id"]
    summary["fixture_manifest_sha256"] = meta["fixture_manifest_sha256"]
    output = state / "summary"
    output.mkdir(exist_ok=True)
    (output / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    csv_table(output / "paired-library-starts.csv", rows)
    csv_table(output / "query-swaps.csv", swaps)
    last = events[-1]
    client = tracking.recorded_client(ROOT, last["mlflow_tracking_uri"])
    for name, metrics in summary["equal_cell"]["paired"].items():
        client.log_metric(last["mlflow_run_id"], f"development.{name}.auc", metrics["auc"]["mean"])
    client.log_artifacts(last["mlflow_run_id"], str(output), artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
