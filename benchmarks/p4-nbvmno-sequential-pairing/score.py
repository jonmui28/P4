"""Verify sealed trajectories and score exact-target attainment and regret."""

import csv
import json
from pathlib import Path
import sys

import numpy as np

from research_factory import generic_campaign as campaign, tracking
from measurement import ROOT, archive, fresh_starts, reference_starts
from settings import ARMS, BATCH_SIZE, BOOTSTRAP_DRAWS, BOOTSTRAP_SEED, CONTRASTS, HORIZON, INITIAL, START_COUNT
from shuffle_reference import shuffle_order


METRICS = ("restricted_time_to_target", "hit", "mean_trajectory_regret", "terminal_regret")


def score_trace(arm, trace, start, initial, truth):
    ids = [row["candidate"] for row in trace]
    if (len(ids) != HORIZON or len(set(ids)) != HORIZON or ids[:INITIAL] != initial
            or any(type(candidate) is not int or not 0 <= candidate < len(truth) for candidate in ids)):
        raise ValueError(f"Invalid candidate trace for {arm}, start {start}.")
    observed = truth[ids]
    best = np.maximum.accumulate(observed)
    if (not np.array_equal([row["property"] for row in trace], observed)
            or not np.array_equal([row["best"] for row in trace], best)
            or any(row["regret"] is not None for row in trace)):
        raise ValueError("Sealed values differ from the archive or contain regret during selection.")
    if arm == "shuffled_pca":
        for step in range(INITIAL, HORIZON):
            history = ids[:step]
            sources = trace[step]["fit"]["shuffle_sources"]
            if (sorted(sources) != sorted(history) or any(src == dst for src, dst in zip(sources, history, strict=True))
                    or sources != [history[i] for i in shuffle_order(0, start, history)]):
                raise ValueError("A shuffled trajectory used an invalid spectrum source.")
    optimum, span = float(truth.max()), float(np.ptp(truth))
    hits = np.flatnonzero(best == optimum)
    regret = 100 * (optimum - best) / span
    return {"restricted_time_to_target": max(INITIAL, int(hits[0]) + 1) if len(hits) else HORIZON,
            "hit": int(len(hits) > 0), "mean_trajectory_regret": float(regret[INITIAL:].mean()),
            "terminal_regret": float(regret[-1])}


def describe(values, indices):
    data = np.asarray(values, dtype=float)
    return {"mean": float(data.mean()),
            "ci95": np.quantile(data[indices].mean(axis=1), [0.025, 0.975]).tolist()}


def evaluate(responses, x, truth, controls):
    batches = START_COUNT // BATCH_SIZE
    if len(responses) != batches or {row["batch"] for row in responses} != set(range(batches)):
        raise ValueError("Expected every frozen replay block once.")
    if np.ptp(truth) <= 0 or not np.isfinite(truth).all():
        raise ValueError("Archived outcomes must be finite with a positive range.")
    expected_schedule = fresh_starts(x, controls)
    rows = []
    parity = 2 * len(controls)
    seen = set()
    for response in sorted(responses, key=lambda block: block["batch"]):
        batch = response["batch"]
        trajectories = BATCH_SIZE * len(ARMS)
        expected = {"completed_trajectories": trajectories, "archived_slots": trajectories * HORIZON, "physical_measurements": 0}
        if response["observations"] != expected or response["parity_checks"] != (parity if batch == 0 else 0):
            raise ValueError("Archive accounting or matched legacy checks differ from the protocol.")
        if [block["start"] for block in response["blocks"]] != list(range(batch * BATCH_SIZE, (batch + 1) * BATCH_SIZE)):
            raise ValueError("A batch contains an unexpected starting design.")
        for block in response["blocks"]:
            start, initial = block["start"], block["initial"]
            signature = tuple(sorted(initial))
            if initial != expected_schedule[start] or signature in seen or set(block["trajectories"]) != set(ARMS):
                raise ValueError("An arm or an independently generated matched start is missing.")
            seen.add(signature)
            for arm in ARMS:
                trace = block["trajectories"][arm]
                rows.append({"arm": arm, "start": start, **score_trace(arm, trace, start, initial, truth)})
    if len(seen) != START_COUNT or seen & {tuple(sorted(c["initial"])) for c in controls}:
        raise ValueError("Fresh starting sets overlap #27 or have missing starts.")
    indices = np.random.default_rng(BOOTSTRAP_SEED).integers(0, START_COUNT, size=(BOOTSTRAP_DRAWS, START_COUNT))
    values = {arm: {key: np.asarray([row[key] for row in rows if row["arm"] == arm]) for key in METRICS} for arm in ARMS}
    by_arm = {arm: {key: describe(data, indices) for key, data in fields.items()} for arm, fields in values.items()}
    contrasts = {name: {key: describe((values[control][key] - values[test][key]) * (-1 if key == "hit" else 1), indices)
                        for key in METRICS} for name, (control, test) in CONTRASTS.items()}
    metrics = {f"{name}.{key}": outcome for name, group in {**by_arm, **contrasts}.items() for key, outcome in group.items()}
    return {"matched_starts": START_COUNT, "completed_trajectories": len(rows), "slots": len(rows)*HORIZON,
            "initial_slots": len(rows)*INITIAL, "adaptive_slots": len(rows)*(HORIZON-INITIAL),
            "physical_measurements": 0, "new_simulated_observations": 0, "policy_parity_checks": parity,
            "verified_derangements": START_COUNT*(HORIZON-INITIAL), "exact_target_ev": float(truth.max()),
            "exact_target_count": int(np.count_nonzero(truth == truth.max())),
            "initial_hits": int(sum(truth[initial].max() == truth.max() for initial in expected_schedule)),
            "hits": {arm: int(fields["hit"].sum()) for arm, fields in values.items()}, "arms": by_arm,
            "contrasts": contrasts, "bootstrap_draws": BOOTSTRAP_DRAWS, "bootstrap_seed": BOOTSTRAP_SEED,
            "metric_prefix": "nbvmno_sequential_pairing", "comparison_csv": "matched-starts.csv", "metrics": metrics}, rows, expected_schedule


def main():
    charter = campaign.load_charter(Path(sys.argv[1]), ROOT)
    state = campaign._state(ROOT, charter)
    completed = [event for event in campaign._events(ROOT, charter) if event["type"] == "completed"]
    responses = [json.loads((state / "steps" / f"{event['step']:04d}" / "response.json").read_text()) for event in completed]
    with archive() as data:
        summary, rows, starts = evaluate(responses, data["x2"], data["y"], reference_starts())
    summary["charter_id"] = charter["charter_id"]
    output = state / "summary"
    output.mkdir(exist_ok=True)
    (output / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    (output / "start-schedule.json").write_text(json.dumps(starts, indent=2) + "\n", encoding="utf-8")
    with (output / "matched-starts.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    event = completed[-1]
    client = tracking.recorded_client(ROOT, event["mlflow_tracking_uri"])
    for key, value in summary["metrics"].items():
        client.log_metric(event["mlflow_run_id"], f"nbvmno_sequential_pairing.{key}", value["mean"])
    client.log_artifacts(event["mlflow_run_id"], str(output), artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
