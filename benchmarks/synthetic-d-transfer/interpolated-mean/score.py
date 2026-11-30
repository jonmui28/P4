"""Summarize one-step interpolation effects with shared-start inference."""
import json
from pathlib import Path
import sys

import numpy as np

from research_factory import generic_campaign as campaign, tracking

ROOT=Path(__file__).resolve().parent
SPLITS=("development","holdback")
METHODS=("pca","nmf")
METRICS=("mean_gain","joint_gain","deviation_gain","oracle_gain","hull_fraction","changed_fraction",
         "rmse_gain","rank_gain","selection_change")


def metrics(row):
    y=row["gains"]; tau=row["taus"]
    return [y["mean_interp"]-y["ridge"],y["joint_interp"]-y["ridge"],
            y["joint_interp"]-y["mean_interp"],y["oracle_mean"]-y["ridge"],
            row["inside"]/row["eligible"],row["changed"]/row["eligible"],
            row["baseline_rmse"]-row["interpolation_rmse"] if row["inside"] else np.nan,
            tau["mean_interp"]-tau["ridge"] if tau["mean_interp"] is not None and tau["ridge"] is not None else np.nan,
            float(row["choices"]["mean_interp"]!=row["choices"]["ridge"])]


def paired(rows,bootstrap,required_cells):
    cells={name:i for i,name in enumerate(required_cells)}
    arrays=np.full((12,len(cells),len(METRICS)),np.nan)
    for row in rows:
        col=cells[row["library"],row["checkpoint"]]
        if np.isfinite(arrays[row["start"],col,0]):
            raise ValueError("Duplicate paired cell.")
        arrays[row["start"],col]=metrics(row)
    result={}
    for index,name in enumerate(METRICS):
        current=arrays[...,index]
        support=np.isfinite(current).sum(axis=0)
        keep=support>0
        if not np.any(keep):
            result[name]={"mean":None,"ci95":None,"support":support.tolist()}
            continue
        eligible=current[:,keep]
        sampled=eligible[bootstrap]
        valid=np.isfinite(sampled).any(axis=1).all(axis=1)
        if np.any(valid):
            draws=np.nanmean(sampled[valid],axis=1).mean(axis=1)
            interval=np.quantile(draws,[.025,.975]).tolist()
        else:
            interval=None
        result[name]={"mean":float(np.nanmean(eligible,axis=0).mean()),"ci95":interval,
                      "support":support.tolist(),"supported_cells":int(keep.sum())}
    return result


def main():
    charter=campaign.load_charter(Path(sys.argv[1]),ROOT)
    state=campaign._state(ROOT,charter)
    completed=[event for event in campaign._events(ROOT,charter) if event["type"]=="completed"]
    rows=[]
    for start,event in zip(range(12),completed,strict=True):
        archived=json.loads((state/"steps"/f"{event['step']:04d}"/"response.json").read_text())
        if archived["start"]!=start or len(archived["rows"])!=32 or archived["observations"]["new_acquisitions"]!=0:
            raise ValueError("Incomplete retrospective block.")
        rows.extend({"start":start,**row} for row in archived["rows"])
    bootstrap=np.random.default_rng(1729).integers(12,size=(10000,12))
    overall,below,by_lib={},{},{}
    for split in SPLITS:
        ids=sorted({row["library"] for row in rows if row["split"]==split})
        required=[(lib,size) for lib in ids for size in (10,19)]
        if len(ids)!=4:
            raise ValueError("Unexpected library coverage.")
        overall[split],below[split]={},{}
        for method in METHODS:
            selected=[r for r in rows if r["split"]==split and r["method"]==method]
            if len(selected)!=96:
                raise ValueError("Unexpected matched history count.")
            overall[split][method]=paired(selected,bootstrap,required)
            below[split][method]=paired([r for r in selected if not r["at_optimum"]],bootstrap,required)
            for lib in ids:
                by_lib.setdefault(lib,{})[method]=paired([r for r in selected if r["library"]==lib],
                                                         bootstrap,[(lib,10),(lib,19)])
    advance={}
    for method in METHODS:
        d=overall["development"][method]
        h=overall["holdback"][method]
        def lower(item):
            return item["ci95"][0] if item["ci95"] is not None else -np.inf
        advance[method]={
            "mean_only":((d["rmse_gain"]["mean"] or 0)>0 and (d["rank_gain"]["mean"] or 0)>0 and
                          lower(d["mean_gain"])>0 and (h["mean_gain"]["mean"] or 0)>0),
            "joint_adds_gain":lower(d["deviation_gain"])>0 and (h["deviation_gain"]["mean"] or 0)>0,
        }
    summary={"charter_id":charter["charter_id"],"measurements":len(completed),"new_acquisitions":0,
             "common_histories":len(rows)//2,"representation_histories":len(rows),"arm_evaluations":len(rows)*4,
             "model_seed":100,"by_split":overall,"below_optimum":below,"by_library":by_lib,"advance":advance}
    output=state/"summary"
    output.mkdir(exist_ok=True)
    for name,data in (("summary.json",summary),("history-results.json",rows)):
        (output/name).write_text(json.dumps(data,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    last=completed[-1]
    client=tracking.recorded_client(ROOT,last["mlflow_tracking_uri"])
    for split,methods in overall.items():
        for method,result in methods.items():
            for name,item in result.items():
                if item["mean"] is not None:
                    client.log_metric(last["mlflow_run_id"],f"interpolation.{split}.{method}.{name}",item["mean"])
    client.log_artifacts(last["mlflow_run_id"],str(output),artifact_path="campaign_summary")


if __name__=="__main__":
    main()
