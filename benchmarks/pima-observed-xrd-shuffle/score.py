"""Compare historical PIMA forecasts and matched controls on held-out properties."""

import csv
import json
from pathlib import Path
import sys

import numpy as np

from research_factory import generic_campaign as campaign, tracking
from measurement import CHECKPOINTS, MODELS

ROOT=Path(__file__).resolve().parent
INPUT=ROOT/"runs/input"
sys.path.insert(0,str(INPUT/"worker"))
from baseline_score import mean_present, pooled, property_metrics

DRAWS = 3


def evaluate(responses, data, names, prior):
    if len(responses)!=12 or {r["start_id"] for r in responses}!=set(range(12)):
        raise ValueError("Missing or repeated start blocks.")
    reference={(r["library"],int(r["start"]),int(r["checkpoint"])):r for r in prior}
    if set(reference)!={(n,s,c) for n in names for s in range(12) for c in CHECKPOINTS}:
        raise ValueError("Matched attribution metrics are incomplete.")
    rows=[]
    for response in sorted(responses,key=lambda r:r["start_id"]):
        start=response["start_id"]
        if [b["library"] for b in response["libraries"]]!=names:
            raise ValueError("Unexpected archived libraries.")
        for slot, block in enumerate(response["libraries"]):
            name=block["library"]
            if [r["checkpoint"] for r in block["checkpoints"]]!=list(CHECKPOINTS):
                raise ValueError("Unexpected checkpoints.")
            y=data["y"][slot]
            for entry in block["checkpoints"]:
                count=entry["checkpoint"]
                history=data["histories"][slot,start,:count]
                eligible=np.setdiff1d(np.arange(len(y)),history)
                fits=entry["forecasts"]
                if entry["eligible"]!=eligible.tolist() or [fit["draw"] for fit in fits]!=list(range(DRAWS)):
                    raise ValueError("Candidate pool or shuffle count differs.")
                for fit in fits:
                    donors=fit["sources"]
                    if sorted(donors)!=sorted(history) or any(a==b for a,b in zip(history,donors,strict=True)):
                        raise ValueError("The draw did not derange the observed spectra.")
                old=reference[name,start,count]
                predictions=[property_metrics(f,y[eligible],eligible,float(np.ptp(y))) for f in fits]
                row={"library":name,"start":start,"checkpoint":count}
                for model in ("paired","masked","composition","pca"):
                    for key in ("top_decile_recall","coverage90"):
                        row[f"{key}_{model}"]=float(old[f"{key}_{model}"])
                for key in predictions[0]:
                    row[f"{key}_shuffled"]=mean_present([prediction[key] for prediction in predictions])
                row["paired_minus_shuffled"]=100*(row["top_decile_recall_paired"]-row["top_decile_recall_shuffled"])
                row["shuffled_minus_masked"]=100*(row["top_decile_recall_shuffled"]-row["top_decile_recall_masked"])
                row["paired_minus_masked"]=100*(row["top_decile_recall_paired"]-row["top_decile_recall_masked"])
                for draw,prediction in enumerate(predictions,1):
                    row[f"paired_minus_draw_{draw}"]=100*(row["top_decile_recall_paired"]-prediction["top_decile_recall"])
                rows.append(row)
    metrics=[key for key in rows[0] if key not in ("library","start","checkpoint")]
    by_library={n:{key:mean_present([r[key] for r in rows if r["library"]==n]) for key in metrics} for n in names}
    by_checkpoint={str(count):{key:mean_present([r[key] for r in rows if r["checkpoint"]==count])
                              for key in metrics} for count in CHECKPOINTS}
    return {"library_count":len(names),"forecast_sets":len(rows),"shuffle_fits":len(rows)*DRAWS,
            "physical_measurements":0,"new_acquisitions":0,"metric_prefix":"pairing",
            "advance_sequential":False,"metrics":{key:pooled([d[key] for d in by_library.values()]) for key in metrics},
            "by_checkpoint":by_checkpoint,"by_library":by_library},rows


def main():
    charter=campaign.load_charter(Path(sys.argv[1]),ROOT)
    state=campaign._state(ROOT,charter)
    completed=[e for e in campaign._events(ROOT,charter) if e["type"]=="completed"]
    responses=[json.loads((state/"steps"/f"{e['step']:04d}"/"response.json").read_text()) for e in completed]
    names=json.loads((INPUT/"manifest.json").read_text())["libraries"]
    with (INPUT/"attribution-metrics.csv").open(newline="",encoding="utf-8") as f, np.load(INPUT/"replay.npz",allow_pickle=False) as data:
        summary,rows=evaluate(responses,data,names,list(csv.DictReader(f)))
    summary["charter_id"]=charter["charter_id"]
    output=state/"summary"
    output.mkdir(exist_ok=True)
    (output/"summary.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    with (output/"matched-prefixes.csv").open("w",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    last=completed[-1]
    client=tracking.recorded_client(ROOT,last["mlflow_tracking_uri"])
    for name, metric in summary["metrics"].items():
        if metric["mean"] is not None:
            client.log_metric(last["mlflow_run_id"],f"pairing.{name}",metric["mean"])
    client.log_artifacts(last["mlflow_run_id"],str(output),artifact_path="campaign_summary")


if __name__=="__main__":
    main()
