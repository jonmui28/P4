"""Verify trajectories and separate variation across starts from variation across roots."""

import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from research_factory import generic_campaign as campaign, tracking
from measurement import INPUT, ROOT, archive, derange, random_features, schedule
from settings import ARMS, BASELINES, BATCH_SIZE, BOOTSTRAP_DRAWS, BOOTSTRAP_SEED, HORIZON, INITIAL, ROOTS, START_COUNT


METRICS = ("restricted_time_to_target", "hit", "mean_trajectory_regret", "terminal_regret")
CONTRASTS = {
    "shuffled_over_intact": ("pca", "shuffled"),
    "random_over_intact": ("pca", "random"),
    "shuffled_over_composition": ("composition", "shuffled"),
    "random_over_composition": ("composition", "random"),
    "random_over_shuffled": ("shuffled", "random"),
}


def score_trace(trace, arm, root, start, initial, y):
    candidates = [row["candidate"] for row in trace]
    if (len(candidates) != HORIZON or len(set(candidates)) != HORIZON or candidates[:INITIAL] != initial
            or any(type(index) is not int or not 0 <= index < len(y) for index in candidates)
            or not np.array_equal(y[candidates], [row["property"] for row in trace])):
        raise ValueError("Invalid or unmatched sealed trajectory.")
    for index in range(INITIAL, HORIZON):
        history, row = candidates[:index], trace[index]
        if arm == "shuffled":
            sources = row["shuffled_sources"]
            if any(src == target for src, target in zip(sources, history, strict=True)):
                raise ValueError("A shuffled spectrum retained its original pairing.")
            if sources != [history[pos] for pos in derange(history, root, start)]:
                raise ValueError("A shuffled spectrum did not match the frozen randomization.")
        else:
            scales = np.asarray(row["pc_scales"])
            if scales.shape != (2,) or not np.isfinite(scales).all() or np.any(scales <= 0):
                raise ValueError("Invalid matched PCA scales.")
            features = random_features(history, root, start, scales)
            if sha256(features.tobytes()).hexdigest() != row["feature_sha256"]:
                raise ValueError("A random-feature draw did not reproduce.")
    optimum, span = y.max(), np.ptp(y)
    best = np.maximum.accumulate(y[candidates])
    hits = np.flatnonzero(best == optimum)
    regret = 100 * (optimum - best) / span
    return {"restricted_time_to_target": max(INITIAL, int(hits[0]) + 1) if len(hits) else HORIZON,
            "hit": int(len(hits) > 0), "mean_trajectory_regret": float(regret[INITIAL:].mean()),
            "terminal_regret": float(regret[-1])}


def baselines():
    with (INPUT / "matched-starts.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) != START_COUNT * len(BASELINES):
        raise ValueError("P4 #32 baseline rows are incomplete.")
    by_arm = {}
    for arm in BASELINES:
        records = sorted((row for row in rows if row["arm"] == arm), key=lambda row: int(row["start"]))
        if [int(row["start"]) for row in records] != list(range(START_COUNT)):
            raise ValueError("P4 #32 baselines do not cover all matched starts.")
        by_arm[arm] = {key: np.asarray([float(row[key]) for row in records]) for key in METRICS}
    return by_arm


def describe(values, indices):
    return {"mean": float(values.mean()), "ci95": np.quantile(values[indices].mean(axis=1), [0.025, 0.975]).tolist()}


def summarize(values, indices):
    arms = {arm: {key: describe(data, indices) for key, data in outcomes.items()} for arm, outcomes in values.items()}
    contrasts = {name: {key: describe((values[control][key] - values[test][key]) * (-1 if key == "hit" else 1), indices)
                        for key in METRICS} for name, (control, test) in CONTRASTS.items()}
    return {"arms": arms, "contrasts": contrasts}


def evaluate(responses, starts, y):
    batches = START_COUNT // BATCH_SIZE
    if len(starts) != START_COUNT or np.ptp(y) <= 0 or not np.isfinite(y).all():
        raise ValueError("Invalid start schedule or property range.")
    if len(responses) != batches or {x["batch"] for x in responses} != set(range(batches)):
        raise ValueError("Expected each replay block exactly once.")
    count = BATCH_SIZE * len(ARMS) * len(ROOTS)
    expected = {"completed_trajectories": count, "archived_slots": count * HORIZON, "physical_measurements": 0}
    rows = []
    for response in sorted(responses, key=lambda row: row["batch"]):
        batch = response["batch"]
        if response["observations"] != expected or response["parity_checks"] != (HORIZON-INITIAL if batch == 0 else 0):
            raise ValueError("Replay accounting or the original-root parity check differs.")
        if [block["start"] for block in response["blocks"]] != list(range(batch * BATCH_SIZE, (batch+1) * BATCH_SIZE)):
            raise ValueError("Replay block does not have its four expected starts.")
        for block in response["blocks"]:
            start, initial = block["start"], block["initial"]
            if initial != starts[start] or set(block["traces"]) != {str(root) for root in ROOTS}:
                raise ValueError("Replay does not match the frozen schedule and randomization roots.")
            for root in ROOTS:
                traces = block["traces"][str(root)]
                if set(traces) != set(ARMS):
                    raise ValueError("Missing replay arm.")
                for arm in ARMS:
                    rows.append({"root": root, "arm": arm, "start": start,
                                 **score_trace(traces[arm], arm, root, start, initial, y)})

    baseline = baselines()
    indices = np.random.default_rng(BOOTSTRAP_SEED).integers(0, START_COUNT, size=(BOOTSTRAP_DRAWS, START_COUNT))
    pools = {}
    for root in ROOTS:
        pools[root] = {}
        for arm in ARMS:
            selected = [row for row in rows if row["root"] == root and row["arm"] == arm]
            pools[root][arm] = {key: np.asarray([row[key] for row in selected]) for key in METRICS}
    per_root = {str(root): summarize({**baseline, **data}, indices) for root, data in pools.items()}
    mean_across_roots = {arm: {key: np.mean([data[arm][key] for data in pools.values()], axis=0) for key in METRICS}
                         for arm in ARMS}
    pooled = summarize({**baseline, **mean_across_roots}, indices)
    original = describe(baseline["pca"]["restricted_time_to_target"] - baseline["shuffled_pca"]["restricted_time_to_target"], indices)
    root_spread = {}
    for contrast in CONTRASTS:
        means = [data["contrasts"][contrast]["restricted_time_to_target"]["mean"] for data in per_root.values()]
        root_spread[contrast] = {"minimum": min(means), "maximum": max(means), "positive_roots": sum(value > 0 for value in means)}
    metrics = {f"{name}.{key}": value for name, data in {**pooled["arms"], **pooled["contrasts"]}.items() for key, value in data.items()}
    result = {"starts": START_COUNT, "randomization_roots": list(ROOTS), "trajectories": len(rows), "slots": len(rows)*HORIZON,
              "initial_slots": len(rows)*INITIAL, "adaptive_slots": len(rows)*(HORIZON-INITIAL),
              "physical_measurements": 0, "new_simulated_observations": 0, "parity_checks": HORIZON-INITIAL,
              "verified_derangements": START_COUNT*len(ROOTS)*(HORIZON-INITIAL),
              "verified_random_feature_draws": START_COUNT*len(ROOTS)*(HORIZON-INITIAL),
              "original_shuffle_over_intact": original, "pooled": pooled, "per_root": per_root, "root_spread": root_spread,
              "metric_prefix": "nbvmno_pairing_placebo", "comparison_csv": "root-starts.csv", "metrics": metrics}
    return result, rows


def main():
    charter = campaign.load_charter(Path(sys.argv[1]), ROOT)
    state = campaign._state(ROOT, charter)
    completed = [event for event in campaign._events(ROOT, charter) if event["type"] == "completed"]
    responses = [json.loads((state / "steps" / f"{event['step']:04d}" / "response.json").read_text()) for event in completed]
    with archive() as data, threadpool_limits(limits=1):
        summary, rows = evaluate(responses, schedule(), data["y"])
    summary["charter_id"] = charter["charter_id"]
    output = state / "summary"
    output.mkdir(exist_ok=True)
    (output / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    with (output / "root-starts.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    event = completed[-1]
    client = tracking.recorded_client(ROOT, event["mlflow_tracking_uri"])
    for key, value in summary["metrics"].items():
        client.log_metric(event["mlflow_run_id"], f"nbvmno_pairing_placebo.{key}", value["mean"])
    client.log_artifacts(event["mlflow_run_id"], str(output), artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
