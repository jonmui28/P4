"""Verify archive controls and estimate the paired XRD-by-EI interaction."""

import csv
import json
from pathlib import Path
import sys

import numpy as np

from research_factory import generic_campaign as campaign, tracking


ROOT = Path(__file__).resolve().parent
ARMS = ("x2_only", "intact_mean", "intact_integrated", "shuffled_mean", "shuffled_integrated")
STARTS = 24
INITIAL = 10
TOTAL = 20


def evaluate(blocks, baseline):
    if [block["block"] for block in blocks] != list(range(12)):
        raise ValueError("Expected 12 ordered replay blocks.")
    replay = [row for block in blocks for row in block["trajectories"]]
    if [row["start"] for row in replay] != list(range(STARTS)):
        raise ValueError("Expected 24 ordered matched starts.")
    arrays = {arm: np.empty((STARTS, 11)) for arm in ARMS}
    table, diagnostics = [], []
    parity = 0
    for item in replay:
        start = item["start"]
        if set(item["paths"]) != set(ARMS) or item["zero_width_parity"] != 2:
            raise ValueError("A paired arm or numerical check is missing.")
        parity += item["zero_width_parity"]
        if item["paths"]["x2_only"]["ids"] != baseline[start]["ids"]:
            raise ValueError("The x2-only comparator differs from its archive.")
        for arm, path in item["paths"].items():
            ids = path["ids"]
            regret = np.asarray(path["regret_pp"])
            if len(set(ids)) != TOTAL or ids[:INITIAL] != baseline[start]["initial"]:
                raise ValueError("The policy used a different start or repeated a selection.")
            if len(regret) != 11 or not np.all(np.isfinite(regret)) or np.min(regret) < 0 or np.any(np.diff(regret) > 1e-10):
                raise ValueError("Invalid best-so-far regret.")
            arrays[arm][start] = regret
            table.extend({"start": start, "arm": arm, "observations": n, "candidate": ids[n - 1],
                          "regret_pp": regret[n - INITIAL]} for n in range(INITIAL, TOTAL + 1))
        if len(item["shuffles"]) != 20 or len(item["quadrature"]) != 20:
            raise ValueError("Missing shuffle or quadrature records.")
        shared = {}
        for entry in item["shuffles"]:
            history = item["paths"][entry["arm"]]["ids"][:entry["measurement"] - 1]
            source = entry["sources"]
            if sorted(source) != sorted(history) or len(source) != len(history) or any(a == b for a, b in zip(source, history)):
                raise ValueError("A shuffle uses a hidden spectrum or leaves a measured spectrum paired.")
            if tuple(history) in shared and shared[tuple(history)] != source:
                raise ValueError("The shuffled policies received different derangements on a common history.")
            shared[tuple(history)] = source
        diagnostics.extend({"start": start, **entry} for entry in item["quadrature"])
    for arm in ARMS:
        np.testing.assert_array_equal(arrays[arm][:, 0], arrays["x2_only"][:, 0])
    intact = arrays["intact_mean"] - arrays["intact_integrated"]
    shuffled = arrays["shuffled_mean"] - arrays["shuffled_integrated"]
    comparisons = {"pairing_by_integration": intact - shuffled, "integration_intact": intact,
                   "integration_shuffled": shuffled, "intact_integrated_over_x2": arrays["x2_only"] - arrays["intact_integrated"],
                   "intact_mean_over_x2": arrays["x2_only"] - arrays["intact_mean"],
                   "intact_over_shuffled_integrated": arrays["shuffled_integrated"] - arrays["intact_integrated"]}
    draws = np.random.default_rng(32039).integers(STARTS, size=(20_000, STARTS))

    def estimate(values):
        return {"mean": float(np.mean(values)), "interval95": np.percentile(values[draws].mean(axis=1), (2.5, 97.5)).tolist(),
                "positive": int(np.sum(values > 1e-10))}

    frames = [{"observations": n, "arms": {arm: float(arrays[arm][:, i].mean()) for arm in ARMS},
               "contrasts": {name: estimate(a[:, i]) for name, a in comparisons.items()}}
              for i, n in enumerate(range(INITIAL, TOTAL + 1))]
    result = {"starts": STARTS, "trajectories": STARTS * len(ARMS), "archived_slots": STARTS * len(ARMS) * TOTAL,
              "adaptive_slots": STARTS * len(ARMS) * (TOTAL - INITIAL), "archived_reference_adaptive_slots": STARTS * (TOTAL - INITIAL),
              "physical_measurements": 0, "shuffles_verified": 480, "zero_width_parity": parity, "endpoint": frames[-1],
              "regret_curve": frames, "exact_optimum_hits": {arm: int(np.sum(arrays[arm][:, -1] <= 1e-10)) for arm in ARMS},
              "start_level_endpoint": [{"start": start, **{name: float(values[start, -1]) for name, values in comparisons.items()}}
                                       for start in range(STARTS)],
              "quadrature": {"disagreements": sum(row["candidate"] != row["check_choice"] for row in diagnostics),
                             "material_disagreements": [row for row in diagnostics if row["score_gap"] > 0.002],
                             "different_from_mean_on_same_history": sum(row["candidate"] != row["local_mean_choice"] for row in diagnostics)}}
    return result, table, diagnostics


def main():
    charter = campaign.load_charter(Path(sys.argv[1]), ROOT)
    state = campaign._state(ROOT, charter)
    completed = [row for row in campaign._events(ROOT, charter) if row["type"] == "completed"]
    output = state / "summary"
    output.mkdir(exist_ok=True)
    blocks = [json.loads((state / f"steps/{row['step']:04d}/response.json").read_bytes()) for row in completed]
    baseline = json.loads((ROOT / "runs/input/baseline.json").read_bytes())["starts"]
    result, table, diagnostics = evaluate(blocks, baseline)
    (output / "summary.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    for name, rows in (("regret-trajectories.csv", table), ("quadrature.csv", diagnostics)):
        with (output / name).open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    last = completed[-1]
    client = tracking.recorded_client(ROOT, last["mlflow_tracking_uri"])
    for frame in result["regret_curve"]:
        for arm, error in frame["arms"].items():
            client.log_metric(last["mlflow_run_id"], f"pima_nbvmno.regret.{arm}", error, step=frame["observations"])
        for name, measure in frame["contrasts"].items():
            client.log_metric(last["mlflow_run_id"], f"pima_nbvmno.gain.{name}", measure["mean"], step=frame["observations"])
    client.log_artifacts(last["mlflow_run_id"], str(output), artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
