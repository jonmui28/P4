"""Score sealed next-candidate choices against the archived evaluator truth."""

import csv
import json
from pathlib import Path
import sys

import numpy as np
from scipy.stats import t

from research_factory import generic_campaign as campaign, tracking
from measurement import ARMS, CHECKPOINTS

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
COMPARATORS = ("paired_gp_to_head", "masked_gp_to_head")
GATE_WINS = 6


def summarize_libraries(values):
    gain = float(values.mean())
    margin = float(t.ppf(0.975, len(values) - 1) * values.std(ddof=1) / np.sqrt(len(values)))
    return {"mean_gain_pp": gain, "ci95_pp": [gain - margin, gain + margin],
            "positive_libraries": int(np.count_nonzero(values > 0))}


def evaluate(responses, data, names):
    results = []
    if len(responses) != 12 or {r["start_id"] for r in responses} != set(range(12)):
        raise ValueError("A start block is missing or duplicated.")
    for result in sorted(responses, key=lambda row: row["start_id"]):
        start = result["start_id"]
        if [row["library"] for row in result["libraries"]] != names:
            raise ValueError("Library order differs from the verified archive.")
        for slot, library in enumerate(result["libraries"]):
            if [row["checkpoint"] for row in library["checkpoints"]] != list(CHECKPOINTS):
                raise ValueError("A checkpoint is missing or out of order.")
            truth = data["y"][slot]
            archived = data["histories"][slot, start]
            prop_range = float(np.ptp(truth))
            for row in library["checkpoints"]:
                count = row["checkpoint"]
                eligible = np.setdiff1d(np.arange(len(truth)), archived[:count])
                if set(row["choices"]) != set(ARMS) or any(index not in eligible for index in row["choices"].values()):
                    raise ValueError("An arm selected an unavailable candidate or is missing.")
                best = float(truth[eligible].max())
                regret = {arm: 100 * (best - truth[index]) / prop_range if prop_range else 0.0
                          for arm, index in row["choices"].items()}
                results.append({"library": names[slot], "start": start, "checkpoint": count,
                                **{f"regret_{key}": value for key, value in regret.items()},
                                "gain_over_paired_gp_to_head": regret["paired_gp"] - regret["paired_head"],
                                "gain_over_masked_gp_to_head": regret["masked_gp"] - regret["masked_head"]})
    by_library = {
        name: {arm: float(np.mean([r[f"gain_over_{arm}"] for r in results if r["library"] == name]))
               for arm in COMPARATORS}
        for name in names
    }
    pooled = {arm: summarize_libraries(np.array([row[arm] for row in by_library.values()])) for arm in COMPARATORS}
    by_checkpoint = {
        str(count): {arm: float(np.mean([r[f"gain_over_{arm}"] for r in results if r["checkpoint"] == count]))
                     for arm in COMPARATORS}
        for count in CHECKPOINTS
    }
    thresholds = json.loads((INPUT / "archive-controls.json").read_text(encoding="utf-8"))["threshold_pp"]
    gate = {name: pooled[name]["mean_gain_pp"] >= thresholds[name] and pooled[name]["positive_libraries"] >= GATE_WINS
            for name in COMPARATORS}
    summary = {
        "library_count": len(names), "histories": len(names) * 12, "checkpoints": list(CHECKPOINTS),
        "replay_decisions": len(results) * len(ARMS), "unique_prefix_archive_rows_before_cross_history_reuse": len(names) * 12 * 59,
        "new_acquisitions": 0, "physical_measurements": 0, "pooled": pooled, "by_library_pp": by_library,
        "by_checkpoint_pp": by_checkpoint, "gate": gate, "substantial_gp_contribution": all(gate.values()),
        "half_gap_thresholds_pp": thresholds, "gate_minimum_positive_libraries": GATE_WINS,
    }
    return summary, results


def main():
    charter = campaign.load_charter(Path(sys.argv[1]), ROOT)
    state = campaign._state(ROOT, charter)
    completed = [event for event in campaign._events(ROOT, charter) if event["type"] == "completed"]
    responses = [
        json.loads((state / "steps" / f"{event['step']:04d}" / "response.json").read_text(encoding="utf-8"))
        for event in completed
    ]
    manifest = json.loads((INPUT / "manifest.json").read_text(encoding="utf-8"))
    with np.load(INPUT / "replay.npz", allow_pickle=False) as data:
        summary, rows = evaluate(responses, data, manifest["libraries"])
    summary["charter_id"] = charter["charter_id"]
    output = state / "summary"
    output.mkdir(exist_ok=True)
    (output / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    with (output / "matched-checkpoints.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    last = completed[-1]
    client = tracking.recorded_client(ROOT, last["mlflow_tracking_uri"])
    for arm, stats in summary["pooled"].items():
        client.log_metric(last["mlflow_run_id"], f"replay.gain_over_{arm}_pp", stats["mean_gain_pp"])
    client.log_metric(last["mlflow_run_id"], "replay.substantial_gp_contribution", int(summary["substantial_gp_contribution"]))
    client.log_artifacts(last["mlflow_run_id"], str(output), artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
