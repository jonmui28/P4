"""Validate completed blocks and aggregate paired effects at the start level."""

import csv
import json
from pathlib import Path
import sys

import numpy as np

from research_factory import generic_campaign as campaign, tracking
from sd_study import ARMS, CHECKPOINTS, HORIZON, INITIAL, MARGIN, ORACLE, MODEL_SEEDS, STARTS

CONTRASTS = {"nmf_vs_pca": ("pca", "nmf"), "pca_vs_composition": ("composition", "pca"),
             "nmf_vs_composition": ("composition", "nmf")}
METRICS = ("auc", "early_auc", "final_regret", "hit")


def verify_block(response, start_id):
    if response["start_id"] != start_id or len(response["initial"]) != INITIAL:
        raise ValueError(f"Start block {start_id} has a mismatched start design.")
    results = {}
    for entry in response["trajectories"]:
        ids = [row["candidate"] for row in entry["rows"]]
        if (len(ids) != HORIZON or len(set(ids)) != HORIZON or ids[:INITIAL] != response["initial"]):
            raise ValueError(f"Start block {start_id} has an incomplete or unmatched trajectory.")
        for seed in entry["model_seeds"]:
            key = (entry["arm"], seed)
            if key in results:
                raise ValueError(f"Start block {start_id} contains a duplicate trajectory label.")
            results[key] = entry["statistics"]
    if results.keys() != {(arm, seed) for arm in ARMS for seed in MODEL_SEEDS}:
        raise ValueError(f"Start block {start_id} is missing matched trajectories.")
    swaps = [(row["method"], row["model_seed"], row["checkpoint"]) for row in response["diagnostics"]]
    expected = [(method, label, point) for method, labels in (("pca", MODEL_SEEDS[:1]), ("nmf", MODEL_SEEDS))
                for label in labels for point in CHECKPOINTS]
    if swaps != expected:
        raise ValueError(f"Start block {start_id} has incomplete matched-history diagnostics.")
    return results


def paired_summary(seed_rows):
    groups = {}
    rng = np.random.default_rng(20261130)
    bootstrap = rng.integers(len(seed_rows), size=(10_000, len(seed_rows)))
    for name in CONTRASTS:
        by_metric = {}
        for metric in METRICS:
            key = f"{name}.{metric}"
            effects = np.array([[row[f"{key}.{seed}"] for seed in MODEL_SEEDS] for row in seed_rows])
            means = effects.mean(axis=1)
            low, high = np.quantile(means[bootstrap].mean(axis=1), [0.025, 0.975])
            by_metric[metric] = {
                "mean": float(means.mean()), "ci95": [float(low), float(high)],
                "positive_starts": int(np.count_nonzero(means > 0)),
                "negative_starts": int(np.count_nonzero(means < 0)),
                "between_start_sd": float(means.std(ddof=1)),
                "mean_within_start_seed_range": float(np.ptp(effects, axis=1).mean()),
                "within_start_sign_reversals": int(np.count_nonzero(
                    (effects.min(axis=1) < 0) & (effects.max(axis=1) > 0))),
            }
        groups[name] = by_metric
    return groups


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    root = Path(__file__).resolve().parent
    charter = campaign.load_charter(Path(sys.argv[1]), root)
    state = campaign._state(root, charter)
    completed = [event for event in campaign._events(root, charter) if event["type"] == "completed"]
    seed_rows, swap_rows, response_observations = [], [], []
    distinct = set()
    with np.load(ORACLE, allow_pickle=False) as source:
        phase_fractions = source["phase_fractions"]
    for start_id, event in zip(STARTS, completed, strict=True):
        path = state / "steps" / f'{event["step"]:04d}' / "response.json"
        response = json.loads(path.read_text(encoding="utf-8"))
        results = verify_block(response, start_id)
        row = {"start": start_id, "initial_indices": " ".join(map(str, response["initial"])),
               "initial_regret": response["trajectories"][0]["rows"][INITIAL - 1]["regret"]}
        initial_fractions = phase_fractions[response["initial"]]
        counts = np.bincount(np.argmax(initial_fractions, axis=1), minlength=3)
        for label, count in enumerate(counts, 1):
            row[f"initial.phase_{label}_dominant_count"] = int(count)
            row[f"initial.phase_{label}_maximum_fraction"] = float(initial_fractions[:, label - 1].max())
        for arm in ARMS:
            for metric in METRICS:
                row[f"{arm}.{metric}"] = float(np.mean([results[(arm, seed)][metric] for seed in MODEL_SEEDS]))
        for contrast, (reference, tested) in CONTRASTS.items():
            for seed in MODEL_SEEDS:
                for metric in METRICS:
                    direction = 1 if metric != "hit" else -1
                    row[f"{contrast}.{metric}.{seed}"] = direction * (
                        results[(reference, seed)][metric] - results[(tested, seed)][metric]
                    )
        seed_rows.append(row)
        distinct.update(response["archive_rows"])
        response_observations.append(response["observations"])
        for swap in response["diagnostics"]:
            predicted, oracle = swap["predicted"], swap["oracle"]
            alternate = swap["alternate_restart"]
            swap_rows.append({
                "start": start_id, "method": swap["method"], "model_seed": swap["model_seed"],
                "checkpoint": swap["checkpoint"], "feature_rmse": swap["feature_rmse"],
                "predicted_candidate": predicted["candidate"], "oracle_candidate": oracle["candidate"],
                "rank_gain": predicted["rank"] - oracle["rank"],
                "property_gain": oracle["property"] - predicted["property"],
                "top10_rmse_gain": predicted["top10_rmse"] - oracle["top10_rmse"],
                "restart_geometry_rms": swap["audit"]["restart_geometry_rms"],
                "alternate_predicted_candidate": alternate["predicted"]["candidate"] if alternate else None,
                "alternate_oracle_candidate": alternate["oracle"]["candidate"] if alternate else None,
            })
    summary = {
        "charter_id": charter["charter_id"], "primary_contrast": "nmf_vs_pca", "practical_margin": MARGIN,
        "start_count": len(seed_rows), "model_seeds": list(MODEL_SEEDS), "distinct_archive_rows": len(distinct),
        "paired": paired_summary(seed_rows), "scheduled_initialization_slots": len(STARTS) * len(ARMS) * len(MODEL_SEEDS) * INITIAL,
        "scheduled_adaptive_slots": len(STARTS) * len(ARMS) * len(MODEL_SEEDS) * (HORIZON - INITIAL),
        "computed_slots": sum(obs["computed_slots"] for obs in response_observations),
        "scheduled_slots": sum(obs["scheduled_slots"] for obs in response_observations),
        "oracle_swaps": len(swap_rows), "physical_measurements": 0,
    }
    directory = state / "summary"
    directory.mkdir(exist_ok=True)
    (directory / "summary.json").write_text(json.dumps(summary, allow_nan=False, indent=2) + "\n", encoding="utf-8")
    write_csv(directory / "paired-starts.csv", seed_rows)
    write_csv(directory / "query-swaps.csv", swap_rows)
    last = completed[-1]
    client = tracking.recorded_client(root, last["mlflow_tracking_uri"])
    for name, metrics in summary["paired"].items():
        for metric, result in metrics.items():
            client.log_metric(last["mlflow_run_id"], f"paired.{name}.{metric}", result["mean"])
    for key in ("scheduled_slots", "computed_slots", "oracle_swaps", "physical_measurements"):
        client.log_metric(last["mlflow_run_id"], f"synthetic_d.{key}", summary[key])
    client.log_artifacts(last["mlflow_run_id"], str(directory), artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
