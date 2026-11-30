"""Compare intact and shuffled observed XRD assignments on fixed histories."""
import gzip
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

ROOT=Path(__file__).resolve().parent
INPUT=ROOT/"runs/input"
sys.path.insert(0,str(INPUT/"worker"))
from sd_study import SIMPLEX, fit_seed
from sd_policy import fit_decision, fit_representation

MASTER=731041
REPLICATES=32


def permutations(library,start,checkpoint):
    return np.array([
        np.random.default_rng(int.from_bytes(hashlib.sha256(
            f"{MASTER}/{library}/{start}/{checkpoint}/{rep}".encode("ascii")).digest()[:8],"big")
        ).permutation(checkpoint)
        for rep in range(REPLICATES)
    ])


def select(model,eligible,incumbent):
    forecasts=model.score(eligible,incumbent)
    if any(not np.isfinite(a).all() for a in forecasts):
        raise ValueError("An arm's acquisition array is not finite.")
    index=int(np.argmax(forecasts[2]))
    return int(eligible[index]),float(forecasts[2][index]),forecasts


def replay_library(case, start, composition, scans, outcomes):
    records={(r["method"],r["checkpoint"]):r for r in case["records"]}
    previous_basis={"pca":None,"nmf":None}
    rows=[]
    for checkpoint in (10,19):
        references={method:records[(method,checkpoint)] for method in previous_basis}
        history=np.array(references["pca"]["history"])
        eligible=np.array(references["pca"]["eligible"])
        if (not np.array_equal(eligible,np.flatnonzero(~np.isin(np.arange(len(outcomes)),history)))
                or not np.array_equal(history,references["nmf"]["history"])
                or not np.array_equal(eligible,references["nmf"]["eligible"])
                or len(history)!=checkpoint):
            raise ValueError("The representations do not share the same ordered history and eligibility.")
        # Fit using each composition's original observed property in every arm.
        y=outcomes[history]
        observed=scans[history]
        incumbent=float(y.max())
        reference=select(fit_decision(composition,history,y),eligible,incumbent)
        if reference[0]!=case["composition_refs"][str(checkpoint)]:
            raise ValueError("The composition-only next choice differs from the archive.")
        selected={}
        orders=permutations(case["library"],start,checkpoint)
        for method in previous_basis:
            representation,_,_=fit_representation(method,observed,fit_seed(start,100,checkpoint,2),
                                                  previous_basis[method])
            if method=="nmf" and representation.basis is not None:
                previous_basis[method]=representation.basis
            intact=select(fit_decision(composition,history,y,observed,representation),eligible,incumbent)
            archived=references[method]["predicted"]
            if (intact[0]!=archived["candidate"] or any(
                    not np.allclose(value,archived[key],rtol=1e-8,atol=1e-10)
                    for key,value in zip(("mean","std","ei"),intact[2],strict=True))):
                raise ValueError(f"The intact {method} next choice or forecast differs from the archive.")
            choices=[(intact[0],intact[1])]
            for order in orders:
                # Assignment is shared by the feature predictor and the property GP for this refit.
                result=select(fit_decision(composition,history,y,observed[order],representation),eligible,incumbent)
                choices.append((result[0],result[1]))
            selected[method]=choices
        # All selections are locked before evaluating hidden properties.
        def entry(choice):
            index,ei=choice
            value=float(outcomes[index])
            return {"candidate":index,"ei":ei,"property":value,"gain":max(0.0,value-incumbent)}
        rows.append({"library":case["library"],"checkpoint":checkpoint,"observed":history.tolist(),
                     "eligible_count":len(eligible),"incumbent":incumbent,
                     "below_optimum":bool(incumbent<outcomes.max()),"permutations":orders.tolist(),
                     "composition":entry(reference[:2]),
                     "methods":{method:{"intact":entry(choices[0]),"shuffled":[entry(choice) for choice in choices[1:]]}
                                for method,choices in selected.items()}})
    return rows


def main():
    request,response=map(Path,sys.argv[1:])
    packet=json.loads(request.read_text(encoding="utf-8"))
    start=packet["inputs"]["start"]
    if packet["schema_version"]!=1 or type(start) is not int or not 0<=start<12:
        raise ValueError("Invalid replay start.")
    manifest=json.loads(gzip.decompress((INPUT/"pairing-histories.json.gz").read_bytes()))
    rows=[]
    with threadpool_limits(limits=1):
        for split,meta in manifest.items():
            block=meta["cases"][start]
            if block["start"]!=start:
                raise ValueError("Invalid matched start.")
            with np.load(INPUT/f"{split}.npz",allow_pickle=False) as data:
                composition=data["x2"]@SIMPLEX
                spectra,outcomes=data["xrd"],data["y"]
            for case in block["libraries"]:
                rows.extend({"split":split,**row} for row in
                            replay_library(case,start,composition,spectra[case["index"]],outcomes[case["index"]]))
    if len(rows)!=16:
        raise ValueError("Replay inventory is incomplete.")
    response.write_text(json.dumps({"measurement_id":packet["measurement_id"],"start":start,"rows":rows,
                                    "model_seed":100,"master_seed":MASTER,
                                    "observations":{"verified_histories":len(rows),
                                    "arm_evaluations":len(rows)*(1+2*(REPLICATES+1)),"new_acquisitions":0}},
                                   allow_nan=False)+"\n",encoding="utf-8")


if __name__=="__main__":
    main()
