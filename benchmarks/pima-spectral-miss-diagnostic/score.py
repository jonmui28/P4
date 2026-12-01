"""Decompose the archived recall gap by held-out spectral-error strata."""

import csv
import json
from pathlib import Path
import sys

import numpy as np

from research_factory import generic_campaign as campaign, tracking
from measurement import CHECKPOINTS

ROOT=Path(__file__).resolve().parent
INPUT=ROOT/"runs/input"
sys.path.insert(0,str(INPUT/"worker"))
from baseline_score import pooled

BINS=("low","middle","high")


def ranks(values, ids):
    values=np.asarray(values)
    if values.shape!=ids.shape or not np.isfinite(values).all():
        raise ValueError("Missing candidate scores.")
    order=np.lexsort((ids,-values))
    rank=np.empty(len(ids),dtype=int)
    rank[order]=np.arange(1,len(ids)+1)
    return rank


def partition(entry, truth, ids):
    if entry["eligible"]!=ids.tolist():
        raise ValueError("Candidate pool differs from the sealed forecast.")
    excess=np.array(entry["excess_xrd_error"])
    bins=np.array(entry["strata"])
    if excess.shape!=ids.shape or bins.shape!=ids.shape or not np.isfinite(excess).all():
        raise ValueError("Malformed sealed error strata.")
    expected=np.empty_like(bins)
    for bin_id,subset in enumerate(np.array_split(np.lexsort((ids,excess)),3)):
        expected[subset]=bin_id
    if not np.array_equal(expected,bins):
        raise ValueError("Error strata differ from the prespecified binning.")
    n=len(ids)
    k=int(np.ceil(n/10))
    true_top=ranks(truth,ids)<=k
    pima_rank=ranks(entry["property_mean"]["pima"],ids)
    pca_rank=ranks(entry["property_mean"]["pca"],ids)
    pima_hit=true_top&(pima_rank<=k)
    pca_hit=true_top&(pca_rank<=k)
    pima_only=pima_hit&~pca_hit
    pca_only=pca_hit&~pima_hit
    misses_pima=100*(pima_rank[pca_only]-k)/n
    misses_pca=100*(pca_rank[pima_only]-k)/n
    stats={"n":n,"k":k,"pima_top":int(pima_hit.sum()),"pca_top":int(pca_hit.sum()),
           "recall_gap":100*int(pca_hit.sum()-pima_hit.sum())/k,
           "pima_miss_distances":misses_pima.tolist(),"pca_miss_distances":misses_pca.tolist()}
    for name,group in (("positive",excess>0),("nonpositive",excess<=0)):
        stats[f"{name}_true_top"] = int(np.sum(group & true_top))
        stats[f"{name}_pima_missed"] = int(np.sum(group & true_top & ~pima_hit))
    for bin_id,name in enumerate(BINS):
        within=bins==bin_id
        a=int(np.sum(within&pca_only))
        b=int(np.sum(within&pima_only))
        stats.update({f"{name}_true_top":int(np.sum(within&true_top)),f"{name}_pca_only":a,f"{name}_pima_only":b,
                      f"{name}_contribution":100*(a-b)/k,
                      f"{name}_min_excess":float(excess[within].min()),f"{name}_max_excess":float(excess[within].max()),
                      f"{name}_positive_excess_fraction":float(np.mean(excess[within]>0))})
    if not np.isclose(sum(stats[f"{name}_contribution"] for name in BINS),stats["recall_gap"]):
        raise ValueError("Strata do not add back to the recall gap.")
    details=[{"candidate":int(c),"stratum":BINS[segment],"excess_xrd_error":float(gap),
              "true_top":bool(t),"pima_rank":int(p),"pca_rank":int(q),"pima_only":bool(only_p),"pca_only":bool(only_q)}
             for c,segment,gap,t,p,q,only_p,only_q in zip(ids,bins,excess,true_top,pima_rank,pca_rank,pima_only,pca_only,strict=True)]
    return stats,details


def aggregate(rows):
    output={"recall_gap":float(np.mean([row["recall_gap"] for row in rows]))}
    for name in BINS:
        count=sum(row[f"{name}_true_top"] for row in rows)
        balance=sum(row[f"{name}_pca_only"]-row[f"{name}_pima_only"] for row in rows)
        output[f"{name}_deficit_rate"]=100*balance/count if count else None
        for metric in ("contribution","positive_excess_fraction"):
            output[f"{name}_{metric}"]=float(np.mean([row[f"{name}_{metric}"] for row in rows]))
    for name in ("positive","nonpositive"):
        total=sum(row[f"{name}_true_top"] for row in rows)
        misses=sum(row[f"{name}_pima_missed"] for row in rows)
        output[f"{name}_true_top"]=total
        output[f"{name}_pima_missed"]=misses
        output[f"{name}_pima_miss_rate"]=100*misses/total if total else None
    positive,nonpositive=output["positive_pima_miss_rate"],output["nonpositive_pima_miss_rate"]
    output["positive_minus_nonpositive_miss_rate"]=positive-nonpositive if positive is not None and nonpositive is not None else None
    high,low=output["high_deficit_rate"],output["low_deficit_rate"]
    output["high_minus_low_deficit"]=high-low if high is not None and low is not None else None
    for arm in ("pima","pca"):
        distances=[distance for row in rows for distance in row[f"{arm}_miss_distances"]]
        output[f"{arm}_miss_median_percentile"]=float(np.median(distances)) if distances else None
        output[f"{arm}_miss_within_five_fraction"]=float(np.mean(np.array(distances)<=5)) if distances else None
    return output


def evaluate(responses, data, names):
    if len(responses)!=12 or {r["start_id"] for r in responses}!=set(range(12)):
        raise ValueError("Missing or repeated start block.")
    rows,details=[],[]
    for response in sorted(responses,key=lambda r:r["start_id"]):
        start=response["start_id"]
        if [entry["library"] for entry in response["libraries"]]!=names:
            raise ValueError("Unexpected archived libraries.")
        for slot,entry in enumerate(response["libraries"]):
            name=names[slot]
            y=data["y"][slot]
            ids=np.setdiff1d(np.arange(len(y)),data["histories"][slot,start,:CHECKPOINTS[0]])
            scores, candidates=partition(entry,y[ids],ids)
            key={"library":name,"start":start}
            rows.append({**key,**scores})
            details.extend({**key,**row} for row in candidates)
    by_library={name:aggregate([r for r in rows if r["library"]==name]) for name in names}
    core=next(iter(by_library.values()))
    metrics={key:pooled([row[key] for row in by_library.values()]) for key in core}
    if not np.isclose(metrics["recall_gap"]["mean"],6.18,rtol=0,atol=0.005):
        raise ValueError("Matched recalls do not reproduce the reported 6.18-point gap.")
    summary={"library_count":len(names),"forecast_sets":len(rows),"candidate_records":len(details),
             "new_acquisitions":0,"physical_measurements":0,"new_fits":0,"metric_prefix":"spectral_miss",
             "metrics":metrics,"by_library":by_library,"advance_sequential":False,
             "true_top_sign_counts":{name:{field:sum(row[f"{name}_{field}"] for row in rows)
                  for field in ("true_top","pima_missed")} for name in ("positive","nonpositive")}}
    return summary,rows,details


def dump(path, rows):
    with path.open("w",newline="",encoding="utf-8") as handle:
        writer=csv.DictWriter(handle,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    charter=campaign.load_charter(Path(sys.argv[1]),ROOT)
    state=campaign._state(ROOT,charter)
    completed=[e for e in campaign._events(ROOT,charter) if e["type"]=="completed"]
    responses=[json.loads((state/"steps"/f"{e['step']:04d}"/"response.json").read_text()) for e in completed]
    names=json.loads((INPUT/"manifest.json").read_text())["libraries"]
    with np.load(INPUT/"replay.npz",allow_pickle=False) as data:
        summary,rows,details=evaluate(responses,data,names)
    summary["charter_id"]=charter["charter_id"]
    output=state/"summary"
    output.mkdir(exist_ok=True)
    (output/"summary.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    dump(output/"matched-prefixes.csv",rows)
    dump(output/"candidate-strata.csv",details)
    last=completed[-1]
    client=tracking.recorded_client(ROOT,last["mlflow_tracking_uri"])
    for name,metric in summary["metrics"].items():
        if metric["mean"] is not None:
            client.log_metric(last["mlflow_run_id"],f"spectral_miss.{name}",metric["mean"])
    client.log_artifacts(last["mlflow_run_id"],str(output),artifact_path="campaign_summary")


if __name__=="__main__":
    main()
