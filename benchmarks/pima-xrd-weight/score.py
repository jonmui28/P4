"""Score the sealed historical forecasts against matched P4 held-out outcomes."""

import csv
import json
from pathlib import Path
import sys

import numpy as np

from research_factory import generic_campaign as campaign, tracking
from measurement import CHECKPOINTS

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
sys.path.insert(0, str(INPUT / "worker"))
from baseline_score import mean_present, pooled, property_metrics

PROPERTY_METRICS = ("top_decile_recall", "property_rmse", "coverage90",
                    "interval_width90", "uncertainty_error_spearman")


def restore_spectra(record, reference):
    encoded = np.asarray(record["coords"], dtype=np.float32)
    for index, layer in enumerate(record["layers"]):
        encoded = (encoded @ np.asarray(layer["weights"], dtype=np.float32).T
                   + np.asarray(layer["bias"], dtype=np.float32))
        if index < len(record["layers"]) - 1:
            encoded = np.tanh(encoded)
    square_root = encoded.astype(float) * np.asarray(record["scale"]) + np.asarray(record["center"])
    raw = np.maximum(square_root, 0)**2
    totals = raw.sum(axis=1, keepdims=True)
    predictions = np.divide(raw, totals, out=np.broadcast_to(reference, raw.shape).copy(), where=totals > 0)
    if not np.isfinite(predictions).all():
        raise ValueError("Non-finite inverse XRD transform.")
    return predictions, int(np.count_nonzero(totals == 0))


def score_prefix(row, training, truth, eligible, properties, baseline):
    mean_spectrum = training.mean(axis=0)
    forecasts, fallback = restore_spectra(row["xrd_decoder"], mean_spectrum)
    denominator = np.sum((truth - mean_spectrum)**2)
    if forecasts.shape != truth.shape or denominator <= 0:
        raise ValueError("Sealed spectra cannot be scored against this common prefix.")
    xrd = float(np.sqrt(np.sum((forecasts - truth)**2) / denominator))
    span = float(np.ptp(properties))
    qa = property_metrics(row, properties[eligible], eligible, span)
    best_eligible = float(properties[eligible].max())
    regrets = {}
    for key in ("greedy", "ei"):
        selected = row[f"{key}_choice"]
        if selected not in eligible:
            raise ValueError("Historical model selected an ineligible candidate.")
        regrets[f"next_choice_regret_{key}"] = 100 * (best_eligible - float(properties[selected])) / span
    output = {
        "xrd_nrmse_weighted": xrd, "zero_spectrum_fallbacks": fallback,
        "xrd_nrmse_restored": float(baseline["xrd_nrmse_restored"]), "xrd_nrmse_pca": float(baseline["xrd_nrmse_pca"]),
        "xrd_gain_over_restored": float(baseline["xrd_nrmse_restored"]) - xrd,
        "xrd_gain_over_pca": float(baseline["xrd_nrmse_pca"]) - xrd,
        **regrets,
    }
    for key in PROPERTY_METRICS:
        output[f"{key}_weighted"] = qa[key]
        output[f"{key}_restored"] = float(baseline[f"{key}_restored"])
        output[f"{key}_pca"] = float(baseline[f"{key}_pca"])
    output["top_decile_gain_over_restored"] = qa["top_decile_recall"] - output["top_decile_recall_restored"]
    output["top_decile_gain_over_pca"] = qa["top_decile_recall"] - output["top_decile_recall_pca"]
    return output


def evaluate(responses, data, names, restoration_rows, attribution_rows, expected_environment):
    if len(responses) != 12 or {r["start_id"] for r in responses} != set(range(12)):
        raise ValueError("Missing or repeated start block.")
    def archive_index(rows):
        pairs={(r["library"],int(r["start"]),int(r["checkpoint"])):r for r in rows
               if int(r["checkpoint"]) in CHECKPOINTS}
        if set(pairs)!={(name,start,n) for name in names for start in range(12) for n in CHECKPOINTS}:
            raise ValueError("Incomplete archived controls.")
        return pairs

    restored, masked = archive_index(restoration_rows), archive_index(attribution_rows)
    spectra, properties, histories = (data[key] for key in ("xrd", "y", "histories"))
    results = []
    for response in sorted(responses,key=lambda r:r["start_id"]):
        start = response["start_id"]
        if response["worker_environment"] != expected_environment or response["loss_weight"] != 3.0:
            raise ValueError("Treatment worker differs from the frozen numerical environment or loss weight.")
        if [b["library"] for b in response["libraries"]] != names:
            raise ValueError("Sealed library order differs from the archive.")
        for slot, lib in enumerate(response["libraries"]):
            name = names[slot]
            if [r["checkpoint"] for r in lib["checkpoints"]] != list(CHECKPOINTS):
                raise ValueError("Sealed checkpoint list differs.")
            for row in lib["checkpoints"]:
                n = row["checkpoint"]
                history = histories[slot,start,:n]
                eligible = np.setdiff1d(np.arange(len(properties[slot])),history)
                if row["eligible"] != eligible.tolist():
                    raise ValueError("Treatment candidate pool differs from the archived control.")
                old, mask=restored[name,start,n],masked[name,start,n]
                if int(old["heldout_candidates"]) != len(eligible) or not np.isclose(
                    float(old["top_decile_recall_restored"]),float(mask["top_decile_recall_paired"]),rtol=0,atol=1e-12
                ):
                    raise ValueError("Archived attribution and restoration controls disagree.")
                stats=score_prefix(row,spectra[slot,history],spectra[slot,eligible],eligible,properties[slot],old)
                stats["top_decile_recall_masked"]=float(mask["top_decile_recall_masked"])
                stats["recall_gain_over_masked_pp"]=100*(stats["top_decile_recall_weighted"]-stats["top_decile_recall_masked"])
                stats["recall_gain_over_restored_pp"]=100*stats.pop("top_decile_gain_over_restored")
                stats["recall_gain_over_pca_pp"]=100*stats.pop("top_decile_gain_over_pca")
                results.append({"library":name,"start":start,"checkpoint":n,"heldout_candidates":len(eligible),**stats})
    keys=[key for key in results[0] if key not in {"library","start","checkpoint","heldout_candidates","zero_spectrum_fallbacks"}]
    by_library={name:{key:mean_present([r[key] for r in results if r["library"]==name]) for key in keys}
                for name in names}
    metrics={key:pooled([r[key] for r in by_library.values()]) for key in keys}
    masked_wins=sum(r["recall_gain_over_masked_pp"]>0 for r in by_library.values())
    gate={
        "xrd_gain_over_restored":metrics["xrd_gain_over_restored"]["ci95"][0]>0,
        "recall_gain_over_restored":metrics["recall_gain_over_restored_pp"]["ci95"][0]>0,
        "recall_gain_over_masked":metrics["recall_gain_over_masked_pp"]["ci95"][0]>0,
        "positive_masked_comparisons_at_least_six":masked_wins>=6,
        "recall_competitive_with_PCA":metrics["recall_gain_over_pca_pp"]["ci95"][0]>=-2,
    }
    summary={"library_count":len(names),"forecast_sets":len(results),"new_acquisitions":0,"physical_measurements":0,
             "metric_prefix":"xrd_weight","numerical_environment":expected_environment,"xrd_from_x2":3.0,
             "zero_spectrum_fallbacks":sum(r["zero_spectrum_fallbacks"] for r in results),"metrics":metrics,
             "gate":gate,"advance_sequential":all(gate.values()),"positive_libraries_over_masked":masked_wins,
             "by_library":by_library,"by_checkpoint":{
                 str(n):{key:mean_present([r[key] for r in results if r["checkpoint"]==n]) for key in keys}
                 for n in CHECKPOINTS}}
    return summary,results


def main():
    charter = campaign.load_charter(Path(sys.argv[1]), ROOT)
    state = campaign._state(ROOT, charter)
    events = [event for event in campaign._events(ROOT, charter) if event["type"] == "completed"]
    responses = [json.loads((state / "steps" / f"{event['step']:04d}" / "response.json").read_text(encoding="utf-8"))
                 for event in events]
    manifest = json.loads((INPUT / "manifest.json").read_text(encoding="utf-8"))
    with (INPUT / "restoration-metrics.csv").open(newline="", encoding="utf-8") as handle:
        restoration = list(csv.DictReader(handle))
    with (INPUT / "attribution-metrics.csv").open(newline="", encoding="utf-8") as handle:
        attribution = list(csv.DictReader(handle))
    expected=json.loads((INPUT / "historical-environment.json").read_text())
    with np.load(INPUT / "replay.npz", allow_pickle=False) as data:
        summary, rows = evaluate(responses, data, manifest["libraries"], restoration, attribution, expected)
    summary["charter_id"] = charter["charter_id"]
    output = state / "summary"
    output.mkdir(exist_ok=True)
    (output / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    with (output / "matched-prefixes.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    last = events[-1]
    client = tracking.recorded_client(ROOT, last["mlflow_tracking_uri"])
    for key, value in summary["metrics"].items():
        if value["mean"] is not None:
            client.log_metric(last["mlflow_run_id"], f"xrd_weight.{key}", value["mean"])
    client.log_artifacts(last["mlflow_run_id"], str(output), artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
