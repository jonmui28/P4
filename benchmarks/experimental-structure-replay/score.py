"""Score target attainment and regret after the complete experimental replay."""

import csv
import json
from pathlib import Path
import sys

import numpy as np
from scipy.stats import t

from research_factory import generic_campaign as campaign, tracking
from experimental_data import ROOT, load_datasets, starts_from_grid
from measurement import SCHEDULES
from settings import ARMS, DATASETS, HORIZON, INITIAL, START_COUNT

POLICY_CONTRASTS = {"matern_over_composition": ("composition","matern_mean"),
                    "matern_over_fixed": ("pca","matern_mean"),
                    "fixed_over_composition": ("composition","pca")}
METRICS = ("exact_hits","exact_restricted_time","near_hits","near_restricted_time",
           "mean_regret","final_regret")
GAIN_SIGN = {"exact_hits":-1, "near_hits":-1}


def target(best, value):
    first = np.flatnonzero(best>=value)
    return (1,max(INITIAL,int(first[0])+1)) if len(first) else (0,HORIZON)


def score_trace(trace, initial, truth):
    ids = [entry["candidate"] for entry in trace]
    if (len(ids) != HORIZON or len(set(ids)) != HORIZON or ids[:INITIAL] != initial
            or any(type(i) is not int or not 0 <= i < len(truth) for i in ids)):
        raise ValueError("Invalid sealed experimental candidate trace.")
    y = truth[ids]
    best = np.maximum.accumulate(y)
    if (not np.array_equal([r["property"] for r in trace],y)
            or not np.array_equal([r["best"] for r in trace],best)
            or any(r["regret"] is not None for r in trace)):
        raise ValueError("Trajectory does not match the held-out archived property values.")
    optimum = truth.max()
    span = np.ptp(truth)
    hit,time = target(best,optimum)
    near,near_time = target(best,optimum-0.05*span)
    regret = 100*(optimum-best)/span
    return dict(zip(METRICS, (hit,time,near,near_time,float(regret[INITIAL:].mean()),float(regret[-1])),strict=True))


def describe(values):
    vals = np.asarray(values)
    mean = float(vals.mean())
    margin = float(t.ppf(0.975,len(vals)-1)*vals.std(ddof=1)/np.sqrt(len(vals)))
    return {"mean":mean,"ci95":[mean-margin,mean+margin]}


def evaluate(responses, datasets, schedules):
    if len(responses)!=START_COUNT or {r["start_id"] for r in responses}!=set(range(START_COUNT)):
        raise ValueError("Expected all matched starts exactly once.")
    count = len(DATASETS)*len(ARMS)
    expected = {"completed_trajectories":count,"replay_slots":count*HORIZON,"new_physical_measurements":0}
    rows=[]
    for response in sorted(responses,key=lambda item:item["start_id"]):
        start = response["start_id"]
        if response["observations"]!=expected or [row["task"] for row in response["tasks"]]!=list(DATASETS):
            raise ValueError("Archive accounting or task order differs.")
        for block in response["tasks"]:
            name = block["task"]
            x,_,_,y = datasets[name]
            initial = schedules[name][start]
            if block["initial"]!=initial or set(block["trajectories"])!=set(ARMS):
                raise ValueError("Missing policies or unmatched starts.")
            for arm,trace in block["trajectories"].items():
                stats=score_trace(trace,initial,y)
                rows.append({"task":name,"start":start,"arm":arm,**stats})
    results, metrics = {}, {}
    for name, (x, _, q, y) in datasets.items():
        arms = {arm:[row for row in rows if row["task"]==name and row["arm"]==arm] for arm in ARMS}
        by_arm = {arm:{key:float(np.mean([row[key] for row in records])) for key in METRICS}
                  for arm,records in arms.items()}
        contrasts = {label:{key:describe([
            GAIN_SIGN.get(key,1)*(ref[key]-test[key])
            for ref,test in zip(arms[baseline],arms[treatment],strict=True)])
            for key in METRICS} for label,(baseline,treatment) in POLICY_CONTRASTS.items()}
        best,span = y.max(),np.ptp(y)
        results[name] = {
            "candidates":len(x),"channels":len(q),"units":DATASETS[name][-1],
            "exact_target":float(best),"exact_candidates":int(np.count_nonzero(y==best)),
            "near_target":float(best-0.05*span),"near_candidates":int(np.count_nonzero(y>=best-0.05*span)),
            "initial_exact_hits":int(sum(float(y[start].max())==best for start in schedules[name])),
            "arms":by_arm,"contrasts":contrasts,
        }
        metrics.update({f"{name}.{arm}.{key}":{"mean":value} for arm,stats in by_arm.items()
                        for key,value in stats.items()})
        metrics.update({f"{name}.{label}.{key}":value for label,stats in contrasts.items()
                        for key,value in stats.items()})
    return {"task_count":len(DATASETS),"physical_libraries":3,"matched_starts_per_task":START_COUNT,
            "completed_trajectories":len(rows),"archived_replay_slots":len(rows)*HORIZON,
            "archived_initial_slots":len(rows)*INITIAL,"physical_measurements":0,
            "metric_prefix":"experimental_transfer","comparison_csv":"matched-starts.csv",
            "tasks":results,"metrics":metrics},rows


def main():
    charter = campaign.load_charter(Path(sys.argv[1]),ROOT)
    state = campaign._state(ROOT,charter)
    completed = [event for event in campaign._events(ROOT,charter) if event["type"]=="completed"]
    fitted = json.loads(SCHEDULES.read_text())
    schedules = fitted["starts"]
    datasets = load_datasets()
    for name,entry in datasets.items():
        if schedules[name]!=starts_from_grid(entry[0],DATASETS[name][5]):
            raise ValueError("Sealed starts differ from the frozen composition schedule.")
    responses = [json.loads((state/"steps"/f"{e['step']:04d}"/"response.json").read_text()) for e in completed]
    summary,rows = evaluate(responses,datasets,schedules)
    summary.update(charter_id=charter["charter_id"],policy_parity_checks=fitted["policy_parity_checks"],
                   archive_sha256={name:entry[1] for name,entry in DATASETS.items()})
    output=state/"summary"
    output.mkdir(exist_ok=True)
    (output/"summary.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    with (output/summary["comparison_csv"]).open("w",newline="",encoding="utf-8") as handle:
        writer = csv.DictWriter(handle,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (output/"start-schedule.json").write_bytes(SCHEDULES.read_bytes())
    last=completed[-1]
    client=tracking.recorded_client(ROOT,last["mlflow_tracking_uri"])
    for key,value in summary["metrics"].items():
        client.log_metric(last["mlflow_run_id"],f"experimental_transfer.{key}",value["mean"])
    client.log_artifacts(last["mlflow_run_id"],str(output),artifact_path="campaign_summary")


if __name__=="__main__":
    main()
