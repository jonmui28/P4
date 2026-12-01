"""Seal deployable query structure forecasts without evaluating candidate truth."""

import json
from pathlib import Path
import sys

import numpy as np
from scipy.linalg import cho_solve
from scipy.spatial.distance import cdist
from threadpoolctl import threadpool_limits

from data import CHECKPOINTS, INPUT, START_COUNT, load_libraries

sys.path.insert(0, str(INPUT/"worker"))
from sd_policy import SIMPLEX, fit_decision, fit_representation
from tuned_reference import GRID, grid_gram, kernel, tune_likelihood


def fit_prefix(library, history):
    scans, y = library.spectra[history], library.y[history]
    rep,audit,_ = fit_representation("pca", scans, seed=0)
    if audit["fallback"]:
        raise ValueError("Rank-deficient observed PCA prefix.")
    model = fit_decision(library.x @ SIMPLEX, history, y, scans, rep)
    eligible = np.setdiff1d(np.arange(len(library.x)), history)
    query = model.composition[eligible]
    return model, eligible, query, float(y.max())


def acquire(model, eligible, query, features, incumbent):
    mean, std, ei = model.properties.acquisition(np.column_stack((query,features)),incumbent)
    return {"mean": mean, "ei": ei, "choice":int(eligible[np.argmax(ei)])}


def seal(library, history):
    model, eligible, query, incumbent = fit_prefix(library,history)
    features = model.features
    training = features.training_x
    normalized = features.observed(library.spectra[history])
    distances = cdist(training,training,"sqeuclidean")
    index = tune_likelihood(distances,normalized,"matern32")
    length, ratio = GRID[index]
    gram = grid_gram(distances,"matern32")[index]
    weights = cho_solve((np.linalg.cholesky(gram),True),normalized)
    matern = kernel(cdist(query,training,"sqeuclidean"),"matern32",length) @ weights
    forecasts = {"ridge":features.predict(query),"matern":matern}
    return {
        "checkpoint": len(history),
        "eligible":eligible.tolist(), "history":history,
        "features":{key:value.tolist() for key,value in forecasts.items()},
        "selected":{key:acquire(model,eligible,query,value,incumbent)["choice"]
                    for key,value in forecasts.items()},
        "matern_length":float(length), "matern_ratio":ratio,
    }


def main():
    request_path,response_path = map(Path,sys.argv[1:])
    request = json.loads(request_path.read_text())
    start = request["inputs"]["start"]
    if request["schema_version"] != 1 or type(start) is not int or not 0 <= start < START_COUNT:
        raise ValueError("Invalid archived start.")
    libraries,_,histories = load_libraries()
    with threadpool_limits(limits=1):
        blocks = {name:[seal(libraries[name],history[:n]) for n in CHECKPOINTS]
                  for name,history in histories[str(start)].items()}
    response = {"measurement_id":request["measurement_id"],"start_id":start,"libraries":blocks,
                "observations":{"prediction_sets":sum(map(len,blocks.values())),
                                "new_acquisitions":0,"physical_measurements":0}}
    response_path.write_text(json.dumps(response,allow_nan=False)+"\n",encoding="utf-8")


if __name__ == "__main__":
    main()
