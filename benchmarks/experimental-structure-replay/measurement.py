"""Run the frozen three policies on archived measured outcomes with matched starts."""

import json
from pathlib import Path
import sys

import numpy as np
from scipy.linalg import cho_solve
from scipy.spatial.distance import cdist
from threadpoolctl import threadpool_limits

from experimental_data import INPUT, ROOT, load_datasets, starts_from_grid
from settings import DATASETS, HORIZON, INITIAL, MODEL_SEED, START_COUNT

sys.path.insert(0, str(INPUT/"worker"))
from sd_policy import SIMPLEX, fit_decision, fit_representation
from sd_study import Library, available, fit_seed, trajectory
from tuned_reference import GRID, RATIOS, grid_gram, kernel, point_ei, tune_likelihood

SCHEDULES = ROOT/"runs/replay-starts.json"


class ObservedLibrary(Library):
    def regret(self, best):
        return None


def mean_choice(library, history, start):
    scans, y = library.scans[history], library.y[history]
    rep, audit, _ = fit_representation("pca", scans, fit_seed(start, MODEL_SEED, len(history), 1))
    if audit["fallback"]:
        raise ValueError("Rank-deficient measured PCA prefix.")
    model = fit_decision(library.x, history, y, scans, rep)
    candidates = available(library, history)
    feature_map = model.features
    query = model.composition[candidates]
    train = feature_map.training_x
    training_distances = cdist(train, train, "sqeuclidean")
    seen_scores = feature_map.observed(scans)
    index = tune_likelihood(training_distances, seen_scores, "matern32")
    length, ratio = GRID[index]
    gram = grid_gram(training_distances, "matern32")[index]
    weights = cho_solve((np.linalg.cholesky(gram), True), seen_scores)
    scores = kernel(cdist(query, train, "sqeuclidean"), "matern32", length) @ weights
    ei = point_ei(model.properties, query, scores, float(y.max()))
    winner = int(np.argmax(ei))
    return int(candidates[winner]), {"ei": float(ei[winner]), "length": float(length), "noise_ratio": ratio}


def tuned_trajectory(library, initial, start):
    history = initial.copy()
    rows = []
    best = -np.inf

    def record(candidate, prediction=None):
        nonlocal best
        measured = float(library.y[candidate])
        best = max(best, measured)
        rows.append({"candidate": candidate, "property": measured, "best": best,
                     "regret": None, "prediction": prediction})

    for candidate in history:
        record(candidate)
    while len(history)<HORIZON:
        candidate, prediction = mean_choice(library, history, start)
        history.append(candidate)
        record(candidate, prediction)
    return rows


def preflight():
    controls = json.loads((INPUT/"parity/choices.json").read_text())
    with np.load(INPUT/"parity/fixture.npz",allow_pickle=False) as data:
        x = data["x2"] @ SIMPLEX
        y, spectra, starts = (data[name] for name in ("y","xrd","starts"))
        for slot, expected in enumerate(controls):
            library = ObservedLibrary(x,spectra[slot],y[slot])
            history = starts[slot,0].tolist()
            for arm in ("composition","pca"):
                actual = trajectory(library,history,0,arm,MODEL_SEED,horizon=INITIAL+1)[-1]["candidate"]
                if actual != expected[arm]:
                    raise ValueError("Experimental policy differs from frozen issue 26 baseline.")
            if mean_choice(library,history,0)[0] != expected["matern_mean"]:
                raise ValueError("Experimental policy differs from frozen issue 26 tuned mean.")
    return 3*len(controls)


def startup(datasets):
    check_count = preflight()
    schedules = {name: starts_from_grid(datasets[name][0], spec[5]) for name,spec in DATASETS.items()}
    if schedules["feco_kerr"] != schedules["feco_coercivity"]:
        raise ValueError("The two FeCoNi objectives must start on the same specimens.")
    with SCHEDULES.open("x", encoding="utf-8") as handle:
        json.dump({"starts":schedules,"policy_parity_checks":check_count},handle)


def main():
    request_path,response_path = map(Path,sys.argv[1:])
    request = json.loads(request_path.read_text())
    start = request["inputs"]["start"]
    if request["schema_version"] != 1 or type(start) is not int or not 0 <= start < START_COUNT:
        raise ValueError("Invalid experimental start.")
    with threadpool_limits(limits=1):
        datasets = load_datasets()
        if start == 0 and not SCHEDULES.exists():
            startup(datasets)
        scheduled = json.loads(SCHEDULES.read_text())
        blocks = []
        for name,(x,scans,_,y) in datasets.items():
            library = ObservedLibrary(x @ SIMPLEX, scans, y)
            initial = scheduled["starts"][name][start]
            paths = {arm:trajectory(library,initial,start,arm,MODEL_SEED,horizon=HORIZON)
                     for arm in ("composition","pca")}
            paths["matern_mean"] = tuned_trajectory(library,initial,start)
            blocks.append({"task":name,"initial":initial,"trajectories":paths})
    count = len(blocks)*3
    result = {"measurement_id":request["measurement_id"],"start_id":start,"tasks":blocks,
              "observations":{"completed_trajectories":count,"replay_slots":count*HORIZON,
                              "new_physical_measurements":0}}
    response_path.write_text(json.dumps(result,allow_nan=False)+"\n",encoding="utf-8")


if __name__ == "__main__":
    main()
