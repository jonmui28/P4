"""Score correct pairing against uniform shuffles with paired start blocks."""
import json
from pathlib import Path
import sys

import numpy as np

from research_factory import generic_campaign as campaign, tracking

ROOT=Path(__file__).resolve().parent
METHODS=("pca","nmf")
SPLITS=("development","holdback")
METRICS=("intact_minus_shuffled","intact_minus_composition","shuffled_minus_composition",
         "shuffled_differs_from_intact","intact_differs_from_composition","shuffled_differs_from_composition")


def measures(row,method):
    arms=row["methods"][method]
    intact,shuffled,composition=arms["intact"],arms["shuffled"],row["composition"]
    if len(shuffled)!=32 or len(row["permutations"])!=32:
        raise ValueError("A replay row does not have all 32 permutation scores.")
    expected=list(range(row["checkpoint"]))
    if any(sorted(order)!=expected for order in row["permutations"]):
        raise ValueError("A shuffle did not preserve the measured spectra.")
    shuffled_gain=np.mean([arm["gain"] for arm in shuffled])
    return [intact["gain"]-shuffled_gain,intact["gain"]-composition["gain"],
            shuffled_gain-composition["gain"],
            np.mean([arm["candidate"]!=intact["candidate"] for arm in shuffled]),
            float(intact["candidate"]!=composition["candidate"]),
            np.mean([arm["candidate"]!=composition["candidate"] for arm in shuffled])]


def effects(rows,method,cells,bootstrap):
    lookup={cell:i for i,cell in enumerate(cells)}
    arrays=np.full((12,len(cells),len(METRICS)),np.nan)
    for row in rows:
        position=lookup[row["library"],row["checkpoint"]]
        if np.isfinite(arrays[row["start"],position,0]):
            raise ValueError("A common start appears twice for the same library and checkpoint.")
        arrays[row["start"],position]=measures(row,method)
    counts=np.isfinite(arrays[...,0]).sum(axis=0)
    good=counts>0
    if not good.any():
        return {"counts":counts.tolist(),"estimates":None,"retained_fraction":0.0}
    supported=arrays[:,good]
    sampled=supported[bootstrap]
    present=np.isfinite(sampled[...,0]).any(axis=1).all(axis=1)
    draws=np.nanmean(sampled[present],axis=1).mean(axis=1)
    point=np.nanmean(supported,axis=0).mean(axis=0)
    interval=np.quantile(draws,[.025,.975],axis=0) if len(draws) else None
    omit=np.nanmean(arrays[:,counts>1],axis=0).mean(axis=0) if (counts>1).any() else None
    return {"counts":counts.tolist(),"retained_fraction":float(present.mean()),
            "interval_conditional_on_cell_coverage":not bool(np.all(present)),
            "estimates":{name:{"mean":float(point[i]),"ci95":interval[:,i].tolist() if interval is not None else None}
                        for i,name in enumerate(METRICS)},
            "singleton_omitted_means":dict(zip(METRICS,omit.tolist(),strict=True)) if omit is not None else None}


def main():
    charter=campaign.load_charter(Path(sys.argv[1]),ROOT)
    state=campaign._state(ROOT,charter)
    events=[event for event in campaign._events(ROOT,charter) if event["type"]=="completed"]
    rows=[]
    for start,event in zip(range(12),events,strict=True):
        response=json.loads((state/"steps"/f"{event['step']:04d}"/"response.json").read_text())
        if (response["start"]!=start or len(response["rows"])!=16 or response["model_seed"]!=100 or
                response["observations"]!={"verified_histories":16,"arm_evaluations":1072,"new_acquisitions":0}):
            raise ValueError("Incomplete or unpinned pairing replay block.")
        rows.extend({"start":start,**row} for row in response["rows"])
    bootstrap=np.random.default_rng(731042).integers(12,size=(10_000,12))
    groups,sensitivity,by_library={},{},{}
    for split in SPLITS:
        cohort=[row for row in rows if row["split"]==split]
        ids=sorted({row["library"] for row in cohort})
        if len(ids)!=4 or len(cohort)!=96:
            raise ValueError("A diagnostic cohort lacks complete coverage.")
        cells=[(lib,cp) for lib in ids for cp in (10,19)]
        groups[split]={method:effects(cohort,method,cells,bootstrap) for method in METHODS}
        sensitivity[split]={method:effects([row for row in cohort if row["below_optimum"]],method,cells,bootstrap)
                            for method in METHODS}
        for lib in ids:
            by_library[lib]={method:effects([row for row in cohort if row["library"]==lib],method,
                                           [(lib,10),(lib,19)],bootstrap) for method in METHODS}
    support={}
    for method in METHODS:
        support[method]=all(groups[split][method]["estimates"]["intact_minus_shuffled"]["ci95"][0]>0 and
                            groups[split][method]["estimates"]["intact_minus_composition"]["mean"]>0
                            for split in SPLITS)
    summary={"charter_id":charter["charter_id"],"measurements":len(events),"histories":len(rows),
             "arm_evaluations":67*len(rows),"new_acquisitions":0,"physical_measurements":0,
             "by_split":groups,"below_optimum":sensitivity,"by_library":by_library,"pairing_supported":support}
    output=state/"summary"
    output.mkdir(exist_ok=True)
    for name,item in (("summary.json",summary),("history-results.json",rows)):
        (output/name).write_text(json.dumps(item,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    last=events[-1]
    client=tracking.recorded_client(ROOT,last["mlflow_tracking_uri"])
    for split,methods in groups.items():
        for method,result in methods.items():
            for metric,value in result["estimates"].items():
                client.log_metric(last["mlflow_run_id"],f"pairing.{split}.{method}.{metric}",value["mean"])
    client.log_artifacts(last["mlflow_run_id"],str(output),artifact_path="campaign_summary")


if __name__=="__main__":
    main()
