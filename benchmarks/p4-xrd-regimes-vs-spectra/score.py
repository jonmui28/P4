"""Score matched fixed decisions and equal-budget adaptive trajectories."""

import csv
import json
from pathlib import Path
import sys

import numpy as np
from scipy.spatial.distance import cdist
from scipy.stats import t
from threadpoolctl import threadpool_limits

from research_factory import generic_campaign as campaign, tracking
from forecast_reference import INPUT, ROOT, SIMPLEX, archive, context, features, spectral_acquisition
from measurement import BATCH_SIZE, HORIZON, INITIAL, POLICIES, STARTS, regime_scores


FORECAST_ARMS = ("composition", "actual_spectrum", "spectrum", "actual_regime", "regime")
TRAJECTORY_METRICS = ("restricted_time", "hit", "mean_regret", "terminal_regret")
CONTRASTS = {"regime_over_spectrum": ("spectrum", "regime"), "regime_over_composition": ("composition", "regime"),
             "spectrum_over_composition": ("composition", "spectrum")}


def read_rows(name):
    with (INPUT / name).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def verify_fixed(record, block, reference, x, scans, y):
    eligible, query, base, fit, incumbent = context(block, x)
    if record["history"] != block["history"] or not np.array_equal(record["eligible"], eligible):
        raise ValueError("Archived history or candidate set differs.")
    forecast = record["forecast"]
    actual_spectrum, _ = spectral_acquisition(query, base, fit, incumbent, scans[block["history"]], scans[eligible])
    regime = record["regime"]
    actual_labels = np.argmin(cdist(scans[eligible], np.asarray(regime["centers"])), axis=1)
    actual_regime = regime_scores(query, base, incumbent, regime, actual_labels)
    predictions = {"composition": base.acquisition(query, incumbent), "actual_spectrum": actual_spectrum,
                   "spectrum": (np.asarray(forecast["mean"]), np.asarray(forecast["std"]), np.asarray(forecast["ei"])),
                   "regime": tuple(np.asarray(record[f"regime_{k}"]) for k in ("mean", "std", "ei")),
                   "actual_regime": actual_regime}
    choices = {arm: int(np.argmax(predictions[arm][2])) for arm in FORECAST_ARMS}
    if eligible[choices["spectrum"]] != forecast["choice"] or eligible[choices["regime"]] != record["regime_choice"]:
        raise ValueError("A sealed choice did not reproduce.")
    truth = y[eligible]
    true_order = np.lexsort((eligible, -truth))
    span = float(np.ptp(y))
    k = (len(truth) + 9) // 10
    row = {"start": record["start"], "checkpoint": len(block["history"]),
           "regime_agreement": float(100 * np.mean(np.asarray(regime["predicted"]) == actual_labels)),
           "regime_weight": regime["fit"]["weight"], "spectrum_weight": fit["weight"],
           "regime_bandwidth": regime["band"], "spectrum_bandwidth": forecast["length"]}
    for arm in FORECAST_ARMS:
        index = choices[arm]
        order = np.lexsort((eligible, -predictions[arm][0]))
        row.update({f"{arm}_choice": int(eligible[index]), f"{arm}_regret": float(100 * (truth.max() - truth[index]) / span),
                    f"{arm}_recall": 100 * len(np.intersect1d(order[:k], true_order[:k])) / k})
    for arm, old in (("composition", "composition"), ("spectrum", "forecast"), ("actual_spectrum", "actual")):
        if any(not np.isclose(row[f"{arm}_{key}"], float(reference[f"{old}_{key}"]), atol=1e-10, rtol=0)
               for key in ("choice", "regret")):
            raise ValueError(f"P4 #35 {old} reference differs.")
    for name, (control, test) in {**CONTRASTS, "actual_regime_over_composition": ("composition", "actual_regime"),
                                   "actual_spectrum_over_composition": ("composition", "actual_spectrum"),
                                   "actual_regime_over_regime": ("regime", "actual_regime")}.items():
        row[f"{name}_gain"] = row[f"{control}_regret"] - row[f"{test}_regret"]
    return row


def fixed_summary(rows):
    metrics = {}
    starts = sorted({row["start"] for row in rows})
    for key in (name for name in rows[0] if name.endswith(("_regret", "_gain", "_recall", "_agreement"))):
        values = np.array([np.mean([row[key] for row in rows if row["start"] == start]) for start in starts])
        m = float(values.mean())
        radius = float(t.ppf(.975, len(values) - 1) * values.std(ddof=1) / np.sqrt(len(values)))
        metrics[key] = {"mean": m, "ci95": [m - radius, m + radius]}
    return {"prefixes": len(rows), "metrics": metrics,
            "regime_active": sum(r["regime_weight"] > 0 for r in rows),
            "regime_forecast_switches": sum(r["regime_choice"] != r["actual_regime_choice"] for r in rows),
            "regime_spectrum_switches": sum(r["regime_choice"] != r["spectrum_choice"] for r in rows)}


def score_trace(trace, initial, y):
    candidates = [row["candidate"] for row in trace]
    if (len(candidates) != HORIZON or len(set(candidates)) != HORIZON or candidates[:INITIAL] != initial
            or any(type(index) is not int or not 0 <= index < len(y) for index in candidates)
            or not np.array_equal([row["property"] for row in trace], y[candidates])):
        raise ValueError("Invalid sealed sequential trajectory.")
    best = np.maximum.accumulate(y[candidates])
    optimum = y.max()
    hits = np.flatnonzero(best == optimum)
    regret = 100 * (optimum - best) / np.ptp(y)
    return {"restricted_time": max(INITIAL, int(hits[0]) + 1) if len(hits) else HORIZON,
            "hit": int(len(hits) > 0), "mean_regret": float(regret[INITIAL:].mean()), "terminal_regret": float(regret[-1])}


def trajectory_summary(rows):
    indices = np.random.default_rng(140736).integers(STARTS, size=(20_000, STARTS))

    def estimate(data):
        return {"mean": float(data.mean()), "ci95": np.quantile(data[indices].mean(1), [.025, .975]).tolist()}

    values = {arm: {key: np.array([r[key] for r in rows if r["arm"] == arm]) for key in TRAJECTORY_METRICS} for arm in POLICIES}
    arms = {arm: {key: estimate(data) for key, data in group.items()} for arm, group in values.items()}
    contrasts = {name: {key: estimate((values[control][key] - values[test][key]) * (-1 if key == "hit" else 1))
                        for key in TRAJECTORY_METRICS} for name, (control, test) in CONTRASTS.items()}
    return {"arms": arms, "contrasts": contrasts, "hits": {arm: int(data["hit"].sum()) for arm, data in values.items()}}


def evaluate(responses):
    batches = STARTS // BATCH_SIZE
    if len(responses) != batches or {r["batch"] for r in responses} != set(range(batches)):
        raise ValueError("Incomplete campaign replay blocks.")
    starts = json.loads((INPUT / "start-schedule.json").read_text())
    reference = {(int(r["start"]), int(r["checkpoint"])): r for r in read_rows("fixed-reference.csv")}
    saved = {(r["start"], len(r["history"])): r for r in json.loads((INPUT / "sealed-fits.json").read_text())}
    comp_reference = {int(r["start"]): r for r in read_rows("sequential-reference.csv") if r["arm"] == "composition"}
    fixed_rows, trace_rows = [], []
    with archive() as data, threadpool_limits(limits=1):
        x, scans, y = data["x2"] @ SIMPLEX, features(data["x1"]), data["y"]
        for response in sorted(responses, key=lambda item: item["batch"]):
            batch = response["batch"]
            count = BATCH_SIZE * len(POLICIES)
            if response["observations"] != {"trajectories": count, "archived_slots": count*HORIZON, "physical_measurements": 0}:
                raise ValueError("Replay budget accounting differs.")
            for record in response["fixed"]:
                key = (record["start"], len(record["history"]))
                fixed_rows.append(verify_fixed(record, saved[key], reference.pop(key), x, scans, y))
            if [r["start"] for r in response["blocks"]] != list(range(batch*BATCH_SIZE, (batch+1)*BATCH_SIZE)):
                raise ValueError("Matched starts differ from the scheduled batch.")
            for group in response["blocks"]:
                start, initial = group["start"], group["initial"]
                if initial != starts[start] or set(group["traces"]) != set(POLICIES):
                    raise ValueError("Missing arm or unmatched initial observations.")
                for arm, trace in group["traces"].items():
                    scored = score_trace(trace, initial, y)
                    if arm == "composition":
                        old = comp_reference.pop(start)
                        if any(not np.isclose(scored[key], float(old[prior]), rtol=0, atol=1e-10)
                               for key, prior in (("restricted_time", "restricted_time_to_target"), ("hit", "hit"),
                                                  ("mean_regret", "mean_trajectory_regret"), ("terminal_regret", "terminal_regret"))):
                            raise ValueError("Sequential composition reference differs from #32.")
                    trace_rows.append({"start": start, "arm": arm, **scored})
    if reference or comp_reference or len(fixed_rows) != 48 or len(trace_rows) != 144:
        raise ValueError("Reference reproduction is incomplete.")
    fixed = {"pooled": fixed_summary(fixed_rows), **{str(n): fixed_summary([r for r in fixed_rows if r["checkpoint"] == n]) for n in (10, 20)}}
    sequential = trajectory_summary(trace_rows)
    metrics = {f"fixed.{key}": value for key, value in fixed["pooled"]["metrics"].items()}
    metrics.update({f"sequential.{name}.{key}": value for name, group in {**sequential["arms"], **sequential["contrasts"]}.items()
                    for key, value in group.items()})
    return {"fixed": fixed, "sequential": sequential, "metrics": metrics, "archived_slots": len(trace_rows)*HORIZON,
            "physical_measurements": 0, "new_simulated_observations": 0, "metric_prefix": "xrd_regime_spectra",
            "comparison_csv": "sequential-starts.csv"}, fixed_rows, trace_rows


def main():
    path = Path(sys.argv[1])
    charter = campaign.load_charter(path, ROOT)
    state = campaign._state(ROOT, charter)
    completed = [e for e in campaign._events(ROOT, charter) if e["type"] == "completed"]
    responses = [json.loads((state / "steps" / f"{e['step']:04d}" / "response.json").read_text()) for e in completed]
    summary, fixed, traces = evaluate(responses)
    summary["charter_id"] = charter["charter_id"]
    output = state / "summary"
    output.mkdir(exist_ok=True)
    (output / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    for name, rows in (("fixed-prefixes", fixed), ("sequential-starts", traces)):
        with (output / f"{name}.csv").open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    event = completed[-1]
    client = tracking.recorded_client(ROOT, event["mlflow_tracking_uri"])
    for key, value in summary["metrics"].items():
        client.log_metric(event["mlflow_run_id"], f"xrd_regime_spectra.{key}", value["mean"])
    client.log_artifacts(event["mlflow_run_id"], str(output), artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
