"""Stratify sealed candidate forecasts by their excess spectral error."""

import json
from pathlib import Path
import sys

import numpy as np

INPUT = Path(__file__).resolve().parent / "runs/input"
from reconstruction import decode, restore_spectra


def make_strata(pair, observed_spectra, heldout_spectra, candidates):
    pima,pca=pair["pima"],pair["pca"]
    if pima["eligible"]!=candidates.tolist() or pca["eligible"]!=candidates.tolist():
        raise ValueError("Sealed matched candidate IDs differ.")
    reference=observed_spectra.mean(axis=0)
    divisor=np.sqrt(np.mean(np.sum((heldout_spectra-reference)**2,axis=1)))
    if divisor<=0:
        raise ValueError("Mean-spectrum reference has zero error.")
    pi, _=restore_spectra(pima["xrd_decoder"],reference)
    pc=decode(pca["spectrum"])
    difference=(np.linalg.norm(pi-heldout_spectra,axis=1)-np.linalg.norm(pc-heldout_spectra,axis=1))/divisor
    if not np.isfinite(difference).all():
        raise ValueError("Nonfinite spectral error difference.")
    order=np.lexsort((candidates,difference))
    strata=np.empty(len(candidates),dtype=int)
    for stratum,indices in enumerate(np.array_split(order,3)):
        strata[indices]=stratum
    return {"eligible":candidates.tolist(),"excess_xrd_error":difference.tolist(),"strata":strata.tolist(),
            "property_mean":{name:pair[name]["mean"] for name in ("pima","pca")}}


def main():
    request_path,response_path=map(Path,sys.argv[1:])
    request=json.loads(request_path.read_text())
    start=request["inputs"]["start"]
    if request["schema_version"]!=1 or type(start) is not int or start not in range(12):
        raise ValueError("Invalid archived start.")
    names=json.loads((INPUT/"manifest.json").read_text())["libraries"]
    forecasts=json.loads((INPUT/"forecast-pairs.json").read_text())[str(start)]
    checks=[]
    with np.load(INPUT/"replay.npz",allow_pickle=False) as data:
        for slot,name in enumerate(names):
            spectra=data["xrd"][slot]
            history=data["histories"][slot,start,:20]
            eligible=np.setdiff1d(np.arange(len(spectra)),history)
            checks.append({"library":name,**make_strata(forecasts[name],spectra[history],spectra[eligible],eligible)})
    response={"measurement_id":request["measurement_id"],"start_id":start,"libraries":checks,
              "observations":{"prediction_sets":len(checks),"new_acquisitions":0,"physical_measurements":0}}
    response_path.write_text(json.dumps(response,allow_nan=False)+"\n",encoding="utf-8")


if __name__=="__main__":
    main()
