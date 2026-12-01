"""Evaluate sealed PCA alternatives against held-out archived query properties."""

import csv
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from research_factory import generic_campaign as campaign, tracking
from measurement import INPUT, KERNELS, ROOT, coordinates, measured_archive, normalize_spectra
from sd_policy import PropertyModel


SEED = 140736
DRAWS = 20_000
METRICS = ("regret", "mean_rank", "ei_rank")


def predictions(prefix, spectra):
    eligible = np.asarray(prefix["eligible"])
    if not np.array_equal(eligible, np.setdiff1d(np.arange(len(spectra)), prefix["history"])):
        raise ValueError("Eligible pool differs from the frozen history.")
    query = np.asarray(prefix["composition"])[eligible]
    centered = spectra[eligible] - np.asarray(prefix["origin"])
    basis = np.asarray(prefix["basis"])
    choices = {}
    for dimension, arm in prefix["dimensions"].items():
        scores = (centered @ basis[:int(dimension)].T - np.asarray(arm["center"])) / arm["scale"]
        for kernel, fit in arm["fits"].items():
            model = PropertyModel(**{key: np.asarray(value) if isinstance(value, list) else value
                                     for key, value in fit["model"].items()})
            mean, _, ei = model.acquisition(coordinates(query, scores, fit["ratio"]), prefix["incumbent"])
            choices[kernel, dimension] = (int(np.argmax(ei)), mean, ei, fit["ratio"])
    return choices


def rank(scores, eligible, target):
    return int(np.flatnonzero(np.lexsort((eligible, -scores)) == target)[0]) + 1


def score_prefix(prefix, choices, y, original):
    eligible = np.asarray(prefix["eligible"])
    values = y[eligible]
    target = int(np.argmax(values))
    span = float(np.ptp(y))
    if span <= 0 or not np.isclose(prefix["incumbent"], max(y[prefix["history"]]), atol=1e-12, rtol=0):
        raise ValueError("Property range or incumbent differs from the archive.")
    supported = prefix["rank"] >= 3
    row = {"start": prefix["start"], "checkpoint": len(prefix["history"]), "rank": prefix["rank"],
           "third_supported": int(supported), "third_variance_fraction": prefix["third_variance_fraction"],
           "global_eligible": int(values[target] == y.max()), "composition_regret": float(original["composition_regret"])}
    for kernel in KERNELS:
        for dimension in ("2", "3"):
            key = (kernel, "2" if dimension == "3" and not supported else dimension)
            choice, mean, ei, ratio = choices[key]
            arm = f"{kernel}_{dimension}pc"
            row.update({f"{arm}_choice": int(eligible[choice]),
                        f"{arm}_regret": float(100 * (values[target] - values[choice]) / span),
                        f"{arm}_mean_rank": rank(mean, eligible, target),
                        f"{arm}_ei_rank": rank(ei, eligible, target), f"{arm}_ratio": ratio,
                        f"{arm}_global_hit": int(values[choice] == y.max())})
        for metric in (*METRICS, "choice", "global_hit"):
            if not np.isclose(row[f"{kernel}_2pc_{metric}"], float(original[f"{kernel}_actual_{metric}"]), atol=1e-10, rtol=0):
                raise ValueError(f"{kernel} two-PC {metric} differs from P4 #29.")
        for metric in METRICS:
            row[f"{kernel}_delta_{metric}"] = row[f"{kernel}_3pc_{metric}"] - row[f"{kernel}_2pc_{metric}"]
        row[f"{kernel}_choice_changed"] = int(row[f"{kernel}_3pc_choice"] != row[f"{kernel}_2pc_choice"])
    if not np.isclose(row["separate_2pc_ratio"], float(original["ratio"]), atol=1e-12, rtol=0):
        raise ValueError("Two-PC XRD/composition scale ratio differs from P4 #29.")
    return row


def summarize(rows):
    starts = sorted({row["start"] for row in rows})
    if not starts:
        return None
    indices = np.random.default_rng(SEED).integers(0, len(starts), size=(DRAWS, len(starts)))
    fields = ["composition_regret", *(f"{kernel}_{arm}_{metric}" for kernel in KERNELS
                                       for arm in ("2pc", "3pc", "delta") for metric in METRICS)]
    metrics = {}
    for key in fields:
        values = np.array([np.mean([row[key] for row in rows if row["start"] == start]) for start in starts])
        interval = np.quantile(values[indices].mean(axis=1), [0.025, 0.975]).tolist() if len(starts) > 1 else None
        metrics[key] = {"mean": float(values.mean()), "ci95": interval}
    return {"prefixes": len(rows), "starts": len(starts), "third_supported": sum(row["third_supported"] for row in rows),
            "rank_min": min(row["rank"] for row in rows), "rank_max": max(row["rank"] for row in rows),
            "median_third_variance_fraction": float(np.median([row["third_variance_fraction"] for row in rows])),
            "global_eligible": sum(row["global_eligible"] for row in rows), "metrics": metrics,
            "choice_changes": {kernel: {"changed": sum(row[f"{kernel}_choice_changed"] for row in rows),
                                        "better": sum(row[f"{kernel}_delta_regret"] < -1e-10 for row in rows),
                                        "worse": sum(row[f"{kernel}_delta_regret"] > 1e-10 for row in rows)} for kernel in KERNELS},
            "global_hits": {f"{kernel}_{d}pc": sum(row[f"{kernel}_{d}pc_global_hit"] for row in rows)
                            for kernel in KERNELS for d in (2, 3)}}


def evaluate(prefixes):
    with (INPUT / "reference.csv").open(newline="", encoding="utf-8") as handle:
        original = {(int(row["start"]), int(row["checkpoint"])): row for row in csv.DictReader(handle)}
    expected = {(start, n) for start in range(24) for n in (10, 20)}
    if set(original) != expected or len(prefixes) != len(expected):
        raise ValueError("Expected 48 paired Nb–V–Mn–O prefixes.")
    with measured_archive() as archive, threadpool_limits(limits=1):
        spectra = normalize_spectra(archive["x1"])
        choices = [predictions(prefix, spectra) for prefix in prefixes]
        y = archive["y"]
        rows = [score_prefix(prefix, arms, y, original.pop((prefix["start"], len(prefix["history"]))))
                for prefix, arms in zip(prefixes, choices, strict=True)]
    if original:
        raise ValueError("Some P4 #29 references were unmatched.")
    cohorts = {"all": rows, "10": [row for row in rows if row["checkpoint"] == 10],
               "20": [row for row in rows if row["checkpoint"] == 20]}
    summaries = {key: {"rank_gated": summarize(group),
                       "rank_supported": summarize([row for row in group if row["third_supported"]])}
                 for key, group in cohorts.items()}
    return {"datasets": summaries, "metrics": summaries["all"]["rank_gated"]["metrics"],
            "new_acquisitions": 0, "physical_measurements": 0, "two_pc_reference_prefixes": 48,
            "bootstrap_draws": DRAWS, "bootstrap_seed": SEED,
            "metric_prefix": "nbvmno_pca_dimension", "comparison_csv": "nbvmno-prefixes.csv"}, rows


def main():
    charter = campaign.load_charter(Path(sys.argv[1]), ROOT)
    state = campaign._state(ROOT, charter)
    completed = [event for event in campaign._events(ROOT, charter) if event["type"] == "completed"]
    if len(completed) != 1:
        raise ValueError("Expected one completed retrospective replay block.")
    response = json.loads((state / "steps/0001/response.json").read_text())
    summary, rows = evaluate(response["prefixes"])
    summary["charter_id"] = charter["charter_id"]
    output = state / "summary"
    output.mkdir(exist_ok=True)
    (output / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    with (output / "nbvmno-prefixes.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    event = completed[0]
    client = tracking.recorded_client(ROOT, event["mlflow_tracking_uri"])
    for group, data in summary["datasets"].items():
        for cohort, stats in data.items():
            if stats is None:
                continue
            for key, effect in stats["metrics"].items():
                client.log_metric(event["mlflow_run_id"], f"nbvmno_pca_dimension.{group}.{cohort}.{key}", effect["mean"])
    client.log_artifacts(event["mlflow_run_id"], str(output), artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
