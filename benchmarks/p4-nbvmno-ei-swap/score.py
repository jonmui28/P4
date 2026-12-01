"""Score sealed choices and quantify the matched-start acquisition contrast."""

import csv
import json
from pathlib import Path
import sys

import numpy as np

from research_factory import generic_campaign as campaign, tracking
from measurement import INPUT, MODELS, ROOT, RULES, measured_archive


BOOTSTRAP_SEED = 140736
BOOTSTRAP_DRAWS = 20_000
OUTCOMES = tuple(f"{model}_{rule}_regret" for model in MODELS for rule in RULES)
CONTRASTS = ("mean_gain", "ei_gain", "mean_minus_ei_gain",
             "shared_mean_over_ei", "separate_mean_over_ei", "shared_swap_gain", "separate_swap_gain")


def rank(scores, eligible, index):
    return int(np.flatnonzero(np.lexsort((eligible, -np.asarray(scores))) == index)[0]) + 1


def score_prefix(prefix, y, reference):
    eligible = np.asarray(prefix["eligible"])
    values = y[eligible]
    best_index = int(np.argmax(values))
    span = float(np.ptp(y))
    if span <= 0:
        raise ValueError("Archived property range must be positive.")
    row = {"start": prefix["start"], "checkpoint": len(prefix["history"]), "incumbent": prefix["incumbent"],
           "best_eligible": int(eligible[best_index]), "global_eligible": int(values[best_index] == y.max()),
           "ratio": prefix["ratio"]}
    if (row["global_eligible"] != int(reference["global_best_eligible"])
            or not np.isclose(prefix["incumbent"], max(y[prefix["history"]]), atol=1e-12, rtol=0)):
        raise ValueError("Best eligible status or observed incumbent does not reproduce #29.")
    for model in MODELS:
        forecast = prefix["forecasts"][model]
        for rule in RULES:
            key = f"{model}_{rule}"
            choice = prefix["choices"][model][rule]
            idx = int(np.argmax(forecast[rule]))
            if eligible[idx] != choice:
                raise ValueError("Candidate choice does not reproduce the sealed forecast.")
            row.update({f"{key}_choice": choice, f"{key}_property": float(values[idx]),
                        f"{key}_regret": float(100 * (values[best_index] - values[idx]) / span),
                        f"{key}_winner_property_rank": rank(values, eligible, idx),
                        f"{key}_best_candidate_rank": rank(forecast[rule], eligible, best_index),
                        f"{key}_global_hit": int(values[idx] == y.max())})
        for local, archived in (("ei_choice", "choice"), ("ei_regret", "regret"),
                                ("mean_best_candidate_rank", "mean_rank"), ("ei_best_candidate_rank", "ei_rank"),
                                ("ei_global_hit", "global_hit")):
            if not np.isclose(row[f"{model}_{local}"], float(reference[f"{model}_actual_{archived}"]), atol=1e-10, rtol=0):
                raise ValueError(f"Native {model} actual-XRD {archived} differs from experiment #29.")
        row[f"{model}_mean_over_ei"] = row[f"{model}_ei_regret"] - row[f"{model}_mean_regret"]
        row[f"{model}_swap_gain"] = row[f"{model}_ei_regret"] - row[f"{model}_swapped_ei_regret"]
    for rule in ("mean", "ei"):
        row[f"{rule}_gain"] = row[f"shared_{rule}_regret"] - row[f"separate_{rule}_regret"]
    row["mean_minus_ei_gain"] = row["mean_gain"] - row["ei_gain"]
    return row


def changes(rows, before, after):
    changed = [row for row in rows if row[f"{before}_choice"] != row[f"{after}_choice"]]
    gains = [row[f"{before}_regret"] - row[f"{after}_regret"] for row in changed]
    better = sum(gain > 1e-10 for gain in gains)
    worse = sum(gain < -1e-10 for gain in gains)
    return {"changed": len(changed), "better": better, "worse": worse, "tied": len(changed) - better - worse,
            "mean_gain_when_changed": float(np.mean(gains)) if gains else None}


def summarize(rows):
    starts = sorted({row["start"] for row in rows})
    indices = np.random.default_rng(BOOTSTRAP_SEED).integers(0, len(starts), size=(BOOTSTRAP_DRAWS, len(starts)))
    metrics = {}
    for field in (*OUTCOMES, *CONTRASTS):
        values = np.array([np.mean([row[field] for row in rows if row["start"] == start]) for start in starts])
        low, high = np.quantile(values[indices].mean(axis=1), [0.025, 0.975])
        metrics[field] = {"mean": float(values.mean()), "ci95": [float(low), float(high)]}
    counts = {key: changes(rows, before, after) for key, before, after in (
        ("shared_mean_vs_ei", "shared_ei", "shared_mean"),
        ("separate_mean_vs_ei", "separate_ei", "separate_mean"),
        ("shared_uncertainty_swap", "shared_ei", "shared_swapped_ei"),
        ("separate_uncertainty_swap", "separate_ei", "separate_swapped_ei"),
        ("mean_kernel_change", "shared_mean", "separate_mean"),
        ("ei_kernel_change", "shared_ei", "separate_ei"),
    )}
    return {"prefixes": len(rows), "starts": len(starts), "metrics": metrics, "choice_changes": counts,
            "global_eligible": sum(row["global_eligible"] for row in rows),
            "global_hits": {f"{model}_{rule}": sum(row[f"{model}_{rule}_global_hit"] for row in rows)
                            for model in MODELS for rule in RULES}}


def evaluate(prefixes, y):
    with (INPUT / "nbvmno-prefixes.csv").open(newline="", encoding="utf-8") as handle:
        refs = {(int(row["start"]), int(row["checkpoint"])): row for row in csv.DictReader(handle)}
    expected = {(start, checkpoint) for start in range(24) for checkpoint in (10, 20)}
    if set(refs) != expected or len(prefixes) != len(expected):
        raise ValueError("Expected all 48 paired Nb–V–Mn–O prefixes.")
    rows = [score_prefix(row, y, refs.pop((row["start"], len(row["history"])))) for row in prefixes]
    if refs:
        raise ValueError("Incomplete #29 reference reproduction.")
    overview = summarize(rows)
    overview["by_checkpoint"] = {str(n): summarize([row for row in rows if row["checkpoint"] == n]) for n in (10, 20)}
    return {"new_acquisitions": 0, "physical_measurements": 0, "gp_refits": 0,
            "native_ei_reference_prefixes": 48, "bootstrap_draws": BOOTSTRAP_DRAWS, "bootstrap_seed": BOOTSTRAP_SEED,
            "metric_prefix": "nbvmno_ei_swap", "comparison_csv": "nbvmno-prefixes.csv",
            "primary_contrast": "mean_minus_ei_gain", "nbvmno": overview, "metrics": overview["metrics"]}, rows


def main():
    charter = campaign.load_charter(Path(sys.argv[1]), ROOT)
    state = campaign._state(ROOT, charter)
    completed = [event for event in campaign._events(ROOT, charter) if event["type"] == "completed"]
    if len(completed) != 1:
        raise ValueError("Expected one completed replay block.")
    event = completed[0]
    result = json.loads((state / "steps/0001/response.json").read_text())
    with measured_archive() as archive:
        summary, rows = evaluate(result["prefixes"], archive["y"])
    summary["charter_id"] = charter["charter_id"]
    output = state / "summary"
    output.mkdir(exist_ok=True)
    (output / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    with (output / "nbvmno-prefixes.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    client = tracking.recorded_client(ROOT, event["mlflow_tracking_uri"])
    for key, value in summary["metrics"].items():
        client.log_metric(event["mlflow_run_id"], f"nbvmno_ei_swap.{key}", value["mean"])
    client.log_artifacts(event["mlflow_run_id"], str(output), artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
