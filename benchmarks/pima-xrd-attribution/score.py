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

CONTRASTS = {
    "paired_minus_masked": ("paired","masked"), "paired_minus_pca": ("paired","pca"),
    "masked_minus_composition": ("masked","composition"), "paired_minus_composition": ("paired","composition"),
}


def evaluate(responses, data, names, prior):
    if len(responses)!=12 or {r["start_id"] for r in responses}!=set(range(12)):
        raise ValueError("Missing or repeated start blocks.")
    reference={(r["library"],int(r["start"]),int(r["checkpoint"])):r for r in prior
               if int(r["checkpoint"]) in CHECKPOINTS}
    if set(reference)!={(n,s,c) for n in names for s in range(12) for c in CHECKPOINTS}:
        raise ValueError("Restored metric controls are incomplete.")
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
            scale=float(np.ptp(y))
            for entry in block["checkpoints"]:
                count=entry["checkpoint"]
                eligible=np.setdiff1d(np.arange(len(y)),data["histories"][slot,start,:count])
                if entry["eligible"]!=eligible.tolist():
                    raise ValueError("Candidate pool changed.")
                old=reference[name,start,count]
                row={"library":name,"start":start,"checkpoint":count,
                     "xrd_paired":float(old["xrd_nrmse_restored"]),"xrd_pca":float(old["xrd_nrmse_pca"])}
                for arm, forecast in entry["forecasts"].items():
                    for metric,value in property_metrics(forecast,y[eligible],eligible,scale).items():
                        row[f"{metric}_{arm}"]=value
                        row[f"{metric}_pca"]=float(old[f"{metric}_pca"]) if old[f"{metric}_pca"] else None
                    for kind in ("greedy","ei"):
                        choice=forecast[f"{kind}_choice"]
                        if choice not in eligible:
                            raise ValueError("Ineligible candidate.")
                        row[f"next_choice_regret_{kind}_{arm}"]=100*(y[eligible].max()-y[choice])/scale
                if not np.isclose(row["top_decile_recall_paired"],float(old["top_decile_recall_restored"]),rtol=0,atol=1e-12):
                    raise ValueError("Restored paired recall did not reproduce.")
                for label,(a,b) in CONTRASTS.items():
                    row[label]=100*(row[f"top_decile_recall_{a}"]-row[f"top_decile_recall_{b}"])
                rows.append(row)
    metrics=[key for key in rows[0] if key not in ("library","start","checkpoint")]
    by_library={name:{key:mean_present([r[key] for r in rows if r["library"]==name]) for key in metrics} for name in names}
    aggregate={key:pooled([b[key] for b in by_library.values()]) for key in metrics}
    wins={key:sum(r[key]>0 for r in by_library.values()) for key in CONTRASTS}
    gate={"xrds_lower_gt_zero":aggregate["paired_minus_masked"]["ci95"][0]>0,
          "xrds_positive_at_least_six":wins["paired_minus_masked"]>=6,
          "pca_lower_at_least_minus_two":aggregate["paired_minus_pca"]["ci95"][0]>=-2}
    return {"library_count":len(names),"forecast_sets":len(rows),"new_acquisitions":0,"physical_measurements":0,
            "metrics":aggregate,"positive_libraries":wins,"gate":gate,"advance_sequential":all(gate.values()),
            "by_library":by_library,"by_checkpoint":{str(n):{key:mean_present([r[key] for r in rows if r["checkpoint"]==n])
            for key in metrics} for n in CHECKPOINTS}},rows


def main():
    charter=campaign.load_charter(Path(sys.argv[1]),ROOT)
    state=campaign._state(ROOT,charter)
    completed=[e for e in campaign._events(ROOT,charter) if e["type"]=="completed"]
    responses=[json.loads((state/"steps"/f"{e['step']:04d}"/"response.json").read_text()) for e in completed]
    names=json.loads((INPUT/"manifest.json").read_text())["libraries"]
    with (INPUT/"restoration-metrics.csv").open(newline="",encoding="utf-8") as f, np.load(INPUT/"replay.npz",allow_pickle=False) as data:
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
            client.log_metric(last["mlflow_run_id"],f"attribution.{name}",metric["mean"])
    client.log_artifacts(last["mlflow_run_id"],str(output),artifact_path="campaign_summary")


if __name__=="__main__":
    main()
