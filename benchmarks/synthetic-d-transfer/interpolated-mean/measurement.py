"""Compare observed-only simplex interpolation with the pinned feature predictor."""
import gzip
import json
from pathlib import Path
import sys

import numpy as np
from scipy.spatial import Delaunay, QhullError
from scipy.stats import kendalltau
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
sys.path.insert(0, str(INPUT / "worker"))
from sd_study import SIMPLEX, fit_seed
from sd_policy import fit_representation, fit_decision
from ei_intervention import expected_improvement

ARMS = ("ridge", "mean_interp", "joint_interp", "oracle_mean")


def simplex_coordinates(training_x, features, query_x, baseline):
    estimated = baseline.copy()
    try:
        mesh = Delaunay(training_x, qhull_options="Qbb Qc Qz Q12")
    except QhullError:
        return estimated, np.zeros(len(query_x),dtype=bool)
    simplex = mesh.find_simplex(query_x,tol=1e-12)
    inside = simplex>=0
    transforms = mesh.transform[simplex[inside]]
    delta = query_x[inside]-transforms[:,2,:]
    first = np.einsum("nij,nj->ni",transforms[:,:2,:],delta)
    weights = np.column_stack((first,1-first.sum(axis=1)))
    estimated[inside] = np.einsum("ij,ijk->ik",weights,features[mesh.simplices[simplex[inside]]])
    return estimated,inside


def compare(model, eligible, incumbent, scans, observed_scans, observed_ids, outcomes, archived):
    coords=model.composition[eligible]
    ridge=model.features.predict(coords)
    order=np.argsort(observed_ids)
    training=model.features.observed(observed_scans)[order]
    interp,inside=simplex_coordinates(model.composition[observed_ids][order],training,coords,ridge)
    a=model.properties.acquisition(np.column_stack((coords,ridge)),incumbent)
    b=model.properties.acquisition(np.column_stack((coords,interp)),incumbent)
    if (eligible[int(np.argmax(a[2]))]!=archived["candidate"]
            or any(not np.allclose(values,archived[key],rtol=1e-8,atol=1e-10)
                   for key,values in zip(("mean","std","ei"),a,strict=True))):
        raise ValueError("The reconstructed ridge baseline differs from the archive.")
    true_features=model.features.observed(scans[eligible])
    oracle=model.properties.acquisition(np.column_stack((coords,true_features)),incumbent)
    scores=(a[2],expected_improvement(b[0],a[1],incumbent),b[2],
            expected_improvement(oracle[0],a[1],incumbent))
    choices={name:int(eligible[int(np.argmax(score))]) for name,score in zip(ARMS,scores,strict=True)}
    gains={name:float(max(0,outcomes[index]-incumbent)) for name,index in choices.items()}
    selected={name:float(outcomes[index]) for name,index in choices.items()}
    taus={}
    for name,score in zip(ARMS[:3],scores[:3],strict=True):
        tau=float(kendalltau(score,scores[3]).statistic)
        taus[name]=tau if np.isfinite(tau) else None
    def rmse(features):
        return float(np.sqrt(np.mean((features[inside]-true_features[inside])**2))) if inside.any() else None
    return {"choices":choices,"values":selected,"gains":gains,"taus":taus,"baseline_rmse":rmse(ridge),
            "interpolation_rmse":rmse(interp),"eligible":len(eligible),"inside":int(inside.sum()),
            "changed":int(np.count_nonzero(np.linalg.norm(interp-ridge,axis=1)>1e-10)),
            "at_optimum":bool(incumbent==outcomes.max())}


def process(split, block):
    with np.load(INPUT/f"{split}.npz",allow_pickle=False) as data:
        composition=data["x2"]@SIMPLEX
        spectra,outcomes=data["xrd"],data["y"]
    rows=[]
    for case in block["libraries"]:
        scans,values=spectra[case["index"]],outcomes[case["index"]]
        basis=None
        for record in case["records"]:
            method,size=record["method"],record["checkpoint"]
            if size==10:
                basis=None
            history=np.array(record["history"])
            eligible=np.array(record["eligible"])
            if not np.array_equal(eligible,np.flatnonzero(~np.isin(np.arange(len(values)),history))):
                raise ValueError("Eligible row IDs do not agree with the history.")
            seen=scans[history]
            repr_,_,_=fit_representation(method,seen,fit_seed(block["start"],100,size,2),basis)
            if method=="nmf" and repr_.basis is not None:
                basis=repr_.basis
            model=fit_decision(composition,history,values[history],seen,repr_)
            result=compare(model,eligible,float(values[history].max()),scans,seen,history,values,record["predicted"])
            rows.append({"split":split,"library":case["library"],"method":method,"checkpoint":size,**result})
    return rows


def main():
    request,response=map(Path,sys.argv[1:])
    packet=json.loads(request.read_text(encoding="utf-8"))
    start=packet["inputs"]["start"]
    if packet["schema_version"] != 1 or type(start) is not int or not 0<=start<12:
        raise ValueError("Invalid replay start.")
    source=json.loads(gzip.decompress((INPUT/"histories.json.gz").read_bytes()))
    with threadpool_limits(limits=1):
        rows=[row for split,meta in source.items() for row in process(split,meta["cases"][start])]
    if len(rows)!=32:
        raise ValueError("The complete interpolation replay needs 32 paired representation histories per start.")
    response.write_text(json.dumps({"measurement_id":packet["measurement_id"],"start":start,"rows":rows,
                    "observations":{"verified_representation_histories":len(rows),"evaluated_arms":4*len(rows),
                                    "new_acquisitions":0}},allow_nan=False)+"\n",encoding="utf-8")


if __name__=="__main__":
    main()
