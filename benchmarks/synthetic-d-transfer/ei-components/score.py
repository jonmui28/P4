"""Score matched histories using joint paired resampling over starts."""
import json
from pathlib import Path
import sys

import numpy as np

from research_factory import generic_campaign as campaign, tracking
from measurement import ARMS, CONTRASTS

ROOT = Path(__file__).resolve().parent
CHECKPOINTS = (10, 19, 39, 59)
METHODS = ("pca", "nmf")
KEYS = tuple(CONTRASTS) + tuple(f"beat_{arm}" for arm in ARMS) + tuple(f"beat_{contrast}" for contrast in CONTRASTS)


def details(records, method, libraries, checkpoints, bootstrap):
    arrays = np.full((12, len(libraries), len(checkpoints), len(KEYS)), np.nan)
    for start in range(12):
        for i, library in enumerate(libraries):
            for j, checkpoint in enumerate(checkpoints):
                rows = [r for r in records if r["scored"] and r["start"] == start and r["method"] == method
                        and r["library"] == library and r["checkpoint"] == checkpoint]
                if rows:
                    values = [[*row["contrasts"].values(), *row["beat"].values(), *(
                        sum(weight*row["beat"][arm] for arm,weight in fn.items()) for fn in CONTRASTS.values()
                    )] for row in rows]
                    arrays[start,i,j] = np.mean(values, axis=0)
    present = np.isfinite(arrays[...,0])
    if not present.any(axis=0).all():
        return {"estimates": None, "support": present.sum(axis=0).tolist()}
    estimate = np.nanmean(arrays, axis=0).mean(axis=(0,1))
    sample = arrays[bootstrap]
    valid = np.isfinite(sample[...,0]).any(axis=1).all(axis=(1,2))
    draws = np.nanmean(sample[valid],axis=1).mean(axis=(1,2))
    intervals = np.quantile(draws,[0.025,0.975],axis=0)
    complete = arrays[present.all(axis=(1,2))]
    return {"support": present.sum(axis=0).tolist(), "bootstrap_draws": len(draws),
            "complete_starts": len(complete),
            "complete_start_means": dict(zip(KEYS, complete.mean(axis=(0,1,2)).tolist(), strict=True)) if len(complete) else None,
            "estimates":{name:{"mean": float(estimate[k]),"ci95": intervals[:,k].tolist()}
                         for k,name in enumerate(KEYS)}}


def priority(primary):
    if any(item["estimates"] is None for item in primary.values()):
        return "unresolved"
    estimates = [item["estimates"] for item in primary.values()]
    if all(d["mean_gain"]["ci95"][0] > 0 and d["mean_minus_uncertainty"]["ci95"][0] > 0 for d in estimates):
        return "mean"
    if all(d["uncertainty_gain"]["ci95"][0] > 0 and d["mean_minus_uncertainty"]["ci95"][1] < 0 for d in estimates):
        return "uncertainty"
    if all(all(d[key]["ci95"][0] > 0 for key in ("joint_gain","joint_minus_mean","joint_minus_uncertainty"))
           for d in estimates):
        return "joint"
    return "unresolved"


def main():
    charter = campaign.load_charter(Path(sys.argv[1]),ROOT)
    state = campaign._state(ROOT,charter)
    events = [e for e in campaign._events(ROOT,charter) if e["type"] == "completed"]
    rows = []
    for start,event in zip(range(12),events,strict=True):
        path = state / "steps" / f"{event['step']:04d}" / "response.json"
        response = json.loads(path.read_text(encoding="utf-8"))
        if response["start"] != start or len(response["records"]) != 48 or response["observations"]["new_acquisitions"] != 0:
            raise ValueError("Replay inventory mismatch.")
        rows.extend({"start":start,**row} for row in response["records"])
    libraries = sorted({row["library"] for row in rows})
    bootstrap = np.random.default_rng(1729).integers(12, size=(10_000,12))
    primary = {method:details(rows,method,libraries,CHECKPOINTS[:2],bootstrap) for method in METHODS}
    summary = {"charter_id":charter["charter_id"],"measurements":len(events),"new_acquisitions":0,
               "expected_histories":len(rows),"verified_histories":sum(row["scored"] for row in rows),
               "excluded_histories":[{k:row[k] for k in ("start","library","method","seed","checkpoint","error")}
                                     for row in rows if not row["scored"]],
               "priority":priority(primary),"primary_checkpoints":[10,19],"primary":primary,
               "by_checkpoint":{str(n):{method:details(rows,method,libraries,(n,),bootstrap) for method in METHODS}
                                for n in CHECKPOINTS},
               "by_library":{lib:{method:details(rows,method,[lib],CHECKPOINTS[:2],bootstrap) for method in METHODS}
                             for lib in libraries},
               "at_optimum_by_checkpoint":{str(n):{method:sum(row.get("at_optimum",0) for row in rows
                    if row["checkpoint"]==n and row["method"]==method) for method in METHODS} for n in CHECKPOINTS}}
    summary["arm_evaluations"] = 4 * summary["verified_histories"]
    output = state/"summary"
    output.mkdir(exist_ok=True)
    (output/"summary.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    with (output/"history-results.json").open("w",encoding="utf-8") as handle:
        json.dump(rows,handle,indent=2,allow_nan=False)
    last=events[-1]
    client=tracking.recorded_client(ROOT,last["mlflow_tracking_uri"])
    for method,result in primary.items():
        for key,stats in (result["estimates"] or {}).items():
            client.log_metric(last["mlflow_run_id"],f"ei_split.{method}.{key}",stats["mean"])
    client.log_artifacts(last["mlflow_run_id"],str(output),artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
