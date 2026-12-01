"""Fit historical composition and masked MAP GP controls for a matched start."""

import json
from pathlib import Path
import sys

import numpy as np
import torch

from measurement import CHECKPOINTS
import reference_model as legacy

INPUT = Path(__file__).resolve().parent / "runs/input"


DRAWS = 3


def derangement(slot, start, count, draw):
    ids = np.arange(count)
    rng = np.random.default_rng(np.random.SeedSequence([814539, slot, start, count, draw]))
    order = rng.permutation(count)
    while np.any(order == ids):
        order = rng.permutation(count)
    return order


def seal(x, history, observed, spectra, candidates, seed, config):
    settings = config["reference_config"]
    ys = legacy.standardize(observed, observed)
    z, _ = legacy.fit_latent(x, spectra, ys, history, "pima_full", settings, seed, config["epochs"])
    ei, mean, std, params, converged = legacy.gp_predict(x,z,history,candidates,ys,seed,config["gp_restarts"])
    scale = max(float(observed.std()), 1e-8)
    if not all(np.isfinite(values).all() for values in (mean,std,ei)):
        raise ValueError("Invalid historical control prediction.")
    return {"mean":(mean*scale+observed.mean()).tolist(),"std":(std*scale).tolist(),"gp_parameters":params,
            "gp_converged":converged,"greedy_choice":int(candidates[np.argmax(mean)]),"ei_choice":int(candidates[np.argmax(ei)])}


def main():
    request_path,response_path=map(Path,sys.argv[1:])
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    request=json.loads(request_path.read_text(encoding="utf-8"))
    start=request["inputs"]["start"]
    if request["schema_version"]!=1 or type(start) is not int or start not in range(12):
        raise ValueError("Invalid start.")
    names=json.loads((INPUT/"manifest.json").read_text())["libraries"]
    config=json.loads((INPUT/"legacy-controls.json").read_text())["config"]
    libraries=[]
    with np.load(INPUT/"replay.npz",allow_pickle=False) as data:
        x,spectra,y,history=(data[k] for k in ("x2","xrd","y","histories"))
        for slot,name in enumerate(names):
            seed=int(np.random.SeedSequence([17292678,slot,start]).generate_state(1)[0])
            checkpoints=[]
            for n in CHECKPOINTS:
                ids=history[slot,start,:n]
                eligible=np.setdiff1d(np.arange(len(x)),ids)
                forecasts=[]
                for draw in range(DRAWS):
                    order=derangement(slot,start,n,draw)
                    shuffled=spectra[slot].copy()
                    shuffled[ids]=spectra[slot,ids[order]]
                    fit=seal(x,ids,y[slot,ids],shuffled,eligible,seed,config)
                    forecasts.append({"draw":draw,"sources":ids[order].tolist(),**fit})
                checkpoints.append({"checkpoint":n,"eligible":eligible.tolist(),"forecasts":forecasts})
            libraries.append({"library":name,"checkpoints":checkpoints})
    result={"measurement_id":request["measurement_id"],"start_id":start,"libraries":libraries,
            "observations":{"prediction_sets":len(names)*len(CHECKPOINTS),"new_acquisitions":0,"physical_measurements":0}}
    response_path.write_text(json.dumps(result,allow_nan=False)+"\n",encoding="utf-8")


if __name__ == "__main__":
    main()
