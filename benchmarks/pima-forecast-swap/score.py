"""Score locked forecast-swap decisions and apply the reviewed screening rule."""

import csv
import json
from pathlib import Path
import sys

import numpy as np
from scipy.stats import t

from research_factory import generic_campaign as campaign, tracking
from measurement import CHECKPOINTS, COMBINATIONS, INPUT, ROOT, matched_forecasts

COMPARISONS = {
    "mean_at_std15": ("m30_s15", "m15_s15"),
    "mean_at_std30": ("m30_s30", "m15_s30"),
    "std_at_mean15": ("m15_s30", "m15_s15"),
    "std_at_mean30": ("m30_s30", "m30_s15"),
    "original_pair": ("m30_s30", "m15_s15"),
}
METRICS = ("regret", "nlpd", "top_nlpd", "other_nlpd", "top_contribution", "other_contribution")
ANCHORS = {
    (10, "m15_s15"): (47.39860, 0.20064),
    (10, "m30_s30"): (48.63110, 0.16758),
    (20, "m15_s15"): (35.63274, -0.29346),
    (20, "m30_s30"): (32.55282, -0.37498),
}


def evaluate_prefix(pair, choices, eligible, truth, span):
    count = (len(eligible) + 9) // 10
    order = np.lexsort((eligible, -truth))
    top, other = order[:count], order[count:]
    forecasts = matched_forecasts(pair, eligible)
    if span <= 0 or len(eligible) < 2 or set(choices) != set(COMBINATIONS):
        raise ValueError("Invalid archived property range or missing sealed decisions.")
    index = {int(candidate): i for i, candidate in enumerate(eligible)}
    rows = {}
    for name, (mean_arm, std_arm) in COMBINATIONS.items():
        mean, std = forecasts[mean_arm][0], forecasts[std_arm][1]
        errors = 0.5 * np.log(2 * np.pi) + np.log(std) + 0.5 * ((truth - mean) / std)**2
        chosen = choices[name]
        regret = 100 * (truth.max() - truth[index[chosen]]) / span
        top_mean, other_mean = float(errors[top].mean()), float(errors[other].mean())
        rows[name] = (float(regret), float(errors.mean()), top_mean, other_mean,
                      top_mean * count / len(eligible), other_mean * len(other) / len(eligible))
    return rows


def describe(values):
    mean = float(np.mean(values))
    radius = float(t.ppf(0.975, len(values) - 1) * np.std(values, ddof=1) / np.sqrt(len(values)))
    return {"mean": mean, "ci95": [mean - radius, mean + radius], "libraries": len(values)}


def check_contrast(effect):
    regret, top_nlpd = effect[:, 0], effect[:, 2]
    wins = int(np.count_nonzero((regret < 0) & (top_nlpd < 0)))
    return {"joint_wins": wins, "passes": bool(wins >= 6 and regret.mean() < 0 and top_nlpd.mean() < 0)}


def summarize(prefix_rows, names):
    checkpoints, flat = {}, {}
    for n in CHECKPOINTS:
        library_means = {
            combination: np.array([
                np.mean([prefix_rows[name, start, n][combination] for start in range(12)], axis=0)
                for name in names
            ]) for combination in COMBINATIONS
        }
        for combination in ("m15_s15", "m30_s30"):
            if not np.allclose(library_means[combination].mean(axis=0)[:2], ANCHORS[n, combination],
                               atol=5.1e-6, rtol=0):
                raise ValueError("Original regret or NLPD differs from the reference rescore.")
        effects = {name: library_means[arm] - library_means[reference]
                   for name, (arm, reference) in COMPARISONS.items()}
        effects["interaction"] = effects["mean_at_std30"] - effects["mean_at_std15"]
        contrasts = {}
        for name, effect in effects.items():
            if not np.allclose(effect[:, 1], effect[:, 4] + effect[:, 5], atol=1e-12, rtol=0):
                raise ValueError("Top and remaining candidate contributions do not recover the overall contrast.")
            metrics = {key: describe(effect[:, i]) for i, key in enumerate(METRICS)}
            screening = {} if name == "interaction" else check_contrast(effect)
            contrasts[name] = {"metrics": metrics, **screening,
                               "by_library": {lib: dict(zip(METRICS, effect[i].tolist(), strict=True))
                                              for i, lib in enumerate(names)}}
            flat.update({f"n{n}_{name}_{key}": value for key, value in metrics.items()})
        mean = contrasts["mean_at_std15"]["passes"] and contrasts["mean_at_std30"]["passes"]
        spread = contrasts["std_at_mean15"]["passes"] and contrasts["std_at_mean30"]["passes"]
        joint = not (mean or spread) and all(contrasts[name]["passes"]
                   for name in ("original_pair", "mean_at_std30", "std_at_mean30"))
        checkpoints[str(n)] = {
            "arms": {arm: {metric: describe(arr[:, i]) for i, metric in enumerate(METRICS)}
                     for arm, arr in library_means.items()},
            "contrasts": contrasts, "qualifies": {"mean": mean, "std": spread, "joint": joint},
        }
    return checkpoints, flat


def evaluate(responses, data, names, forecasts):
    if len(responses) != 12 or {response["start_id"] for response in responses} != set(range(12)):
        raise ValueError("Missing or repeated sealed starts.")
    prefix_rows, csv_rows = {}, []
    properties, histories = data["y"], data["histories"]
    for response in sorted(responses, key=lambda item: item["start_id"]):
        start = response["start_id"]
        if [entry["library"] for entry in response["libraries"]] != names:
            raise ValueError("Sealed library order differs from the original replay.")
        for slot, library in enumerate(response["libraries"]):
            name = names[slot]
            if [row["checkpoint"] for row in library["checkpoints"]] != list(CHECKPOINTS):
                raise ValueError("Sealed checkpoints differ from the original replay.")
            for row in library["checkpoints"]:
                n = row["checkpoint"]
                eligible = np.setdiff1d(np.arange(properties.shape[1]), histories[slot, start, :n])
                scored = evaluate_prefix(forecasts[str(start)][name][str(n)], row["choices"],
                                         eligible, properties[slot, eligible], np.ptp(properties[slot]))
                prefix_rows[name, start, n] = scored
                for arm, result in scored.items():
                    csv_rows.append({"library": name, "start": start, "checkpoint": n, "arm": arm,
                                     "candidate_id": row["choices"][arm], "eligible": len(eligible),
                                     **dict(zip(METRICS, result, strict=True))})
    by_checkpoint, metrics = summarize(prefix_rows, names)
    qualifying = {str(n): [key for key, passed in row["qualifies"].items() if passed]
                  for n, row in by_checkpoint.items()}
    summary = {"library_count": len(names), "forecast_sets": len(prefix_rows), "locked_selections": len(csv_rows),
               "new_acquisitions": 0, "physical_measurements": 0, "new_fits": 0,
               "metric_prefix": "forecast_swap", "original_pairs_verified": True,
               "meets_development_screen": any(qualifying.values()), "qualifying_components": qualifying,
               "advance_sequential": False, "metrics": metrics, "by_checkpoint": by_checkpoint}
    return summary, csv_rows


def main():
    charter = campaign.load_charter(Path(sys.argv[1]), ROOT)
    state = campaign._state(ROOT, charter)
    completed = [event for event in campaign._events(ROOT, charter) if event["type"] == "completed"]
    responses = [json.loads((state / "steps" / f"{event['step']:04d}" / "response.json").read_text())
                 for event in completed]
    names = json.loads((INPUT / "manifest.json").read_text())["libraries"]
    forecasts = json.loads((INPUT / "forecasts.json").read_text())
    with np.load(INPUT / "replay.npz", allow_pickle=False) as data:
        summary, rows = evaluate(responses, data, names, forecasts)
    summary["charter_id"] = charter["charter_id"]
    output = state / "summary"
    output.mkdir(exist_ok=True)
    (output / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    with (output / "matched-prefixes.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    last = completed[-1]
    client = tracking.recorded_client(ROOT, last["mlflow_tracking_uri"])
    for key, value in summary["metrics"].items():
        client.log_metric(last["mlflow_run_id"], f"forecast_swap.{key}", value["mean"])
    for n, checkpoint in summary["by_checkpoint"].items():
        for key, contrast in checkpoint["contrasts"].items():
            if "joint_wins" in contrast:
                client.log_metric(last["mlflow_run_id"], f"forecast_swap.n{n}_{key}_joint_wins", contrast["joint_wins"])
    client.log_artifacts(last["mlflow_run_id"], str(output), artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
