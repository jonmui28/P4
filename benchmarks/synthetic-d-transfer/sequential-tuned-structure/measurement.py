"""Run four adaptive policies from matched starts with an observed-data fit."""

import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
from scipy.linalg import cho_solve, solve_triangular
from scipy.spatial.distance import cdist
from threadpoolctl import threadpool_limits

from fixture import INPUT, OUTPUT, stage
from settings import ARMS, HORIZON, INITIAL, LIBRARY_COUNT, MODEL_SEED, START_COUNT
from sd_policy import SIMPLEX, fit_decision, fit_representation
from sd_study import Library, available, fit_seed, trajectory
from tuned_reference import GRID, LENGTHS, RATIOS, grid_gram, kernel, point_ei, tune_likelihood
from ei_reference import integrated_ei


class SelectionLibrary(Library):
    def regret(self, best):
        return None


def tuned_scores(library, history, start_id, use_variance):
    # Measured spectra and properties populate the fit. Query features only use composition.
    scans, y = library.scans[history], library.y[history]
    rep, audit, _ = fit_representation("pca", scans, fit_seed(start_id, MODEL_SEED, len(history), 1))
    if audit["fallback"]:
        raise ValueError("Two-component PCA is rank deficient for an observed prefix.")
    decision = fit_decision(library.x, history, y, scans, rep)
    candidates = available(library, history)
    features = decision.features
    train = features.training_x
    query = decision.composition[candidates]
    encoded = features.observed(scans)
    train_sq = cdist(train, train, "sqeuclidean")
    query_sq = cdist(query, train, "sqeuclidean")
    kind = "matern32"
    index = tune_likelihood(train_sq, encoded, kind)
    length, ratio = GRID[index]
    factor = np.linalg.cholesky(grid_gram(train_sq, kind)[index])
    coefficients = cho_solve((factor, True), encoded)
    cross = kernel(query_sq, kind, length)
    mean = cross @ coefficients
    incumbent = float(y.max())
    mean_ei = point_ei(decision.properties, query, mean, incumbent)
    mean_choice = int(candidates[np.argmax(mean_ei)])
    scores = mean_ei
    if use_variance:
        solved = solve_triangular(factor, cross.T, lower=True)
        variance = 1 - np.sum(solved**2, axis=0)
        if np.any(variance <= 0) or not np.isfinite(variance).all():
            raise ValueError("Invalid latent variance.")
        cov = encoded.T @ coefficients / len(encoded)
        cov = (cov + cov.T) / 2
        scores = integrated_ei(decision.properties, query, mean, variance, cov, incumbent, 25)
    winner = int(np.argmax(scores))
    chosen = int(candidates[winner])
    info = {"structure_length": float(length), "noise_ratio": ratio,
            "at_length_floor": bool(length == LENGTHS[0]), "at_length_ceiling": bool(length == LENGTHS[-1]),
            "at_noise_floor": ratio == RATIOS[0], "at_noise_ceiling": ratio == RATIOS[-1],
            "mean_choice_on_same_history": mean_choice}
    return chosen, {"ei": float(scores[winner]), "fit": info}


def tuned_trajectory(library, initial, start, use_variance):
    history = initial.copy()
    rows = []
    best = -np.inf

    def record(candidate, prediction=None):
        nonlocal best
        y = float(library.y[candidate])
        best = max(best, y)
        rows.append({"candidate": candidate, "property": y, "best": best, "regret": None,
                     "prediction": prediction})

    for candidate in history:
        record(candidate)
    while len(history) < HORIZON:
        candidate, prediction = tuned_scores(library, history, start, use_variance)
        history.append(candidate)
        record(candidate, prediction)
    return rows


def preflight():
    begin = perf_counter()
    controls = json.loads((INPUT / "parity/controls.json").read_text())
    with np.load(INPUT / "parity/baselines.npz", allow_pickle=False) as data:
        x, scans, y, starts = (data[key] for key in ("x2", "xrd", "y", "starts"))
        x = x @ SIMPLEX
        for slot, references in enumerate(controls["baselines"]):
            library = SelectionLibrary(x, scans[slot], y[slot])
            for arm, expected in references.items():
                rows = trajectory(library, starts[slot, 0].tolist(), 0, arm, MODEL_SEED, horizon=HORIZON)
                if [row["candidate"] for row in rows] != expected:
                    raise ValueError("Issue 11 fixed policy trajectory differs.")
    with np.load(INPUT / "parity/tuned.npz", allow_pickle=False) as data:
        x, scans, y, histories = (data[key] for key in ("x2", "xrd", "y", "histories"))
        x = x @ SIMPLEX
        for slot, references in enumerate(controls["tuned"]):
            library = SelectionLibrary(x, scans[slot], y[slot])
            for count, expected in references.items():
                prefix = histories[slot, 0, :int(count)].tolist()
                for key, variance in (("matern32_gp_mean", False), ("matern32_gp_integrated", True)):
                    if tuned_scores(library, prefix, 0, variance)[0] != expected[key]:
                        raise ValueError("Issue 25 candidate choice differs.")
    return {"baseline_trajectories": 2*len(controls["baselines"]),
            "tuned_choices": sum(len(r)*2 for r in controls["tuned"]),
            "wall_seconds": perf_counter()-begin}


def run_block(data, names, start):
    x, scans, y, starts = (data[key] for key in ("x2", "xrd", "y", "starts"))
    if x.shape != (177, 3) or scans.shape != (LIBRARY_COUNT, 177, 281) or y.shape != (LIBRARY_COUNT, 177):
        raise ValueError("Invalid new library arrays.")
    if starts.shape != (LIBRARY_COUNT, START_COUNT, INITIAL):
        raise ValueError("Invalid new starting schedules.")
    x = x @ SIMPLEX
    blocks = []
    for slot, name in enumerate(names):
        library = SelectionLibrary(x, scans[slot], y[slot])
        initial = starts[slot, start].tolist()
        trajectories = {arm: trajectory(library, initial, start, arm, MODEL_SEED, horizon=HORIZON)
                        for arm in ("composition", "pca")}
        trajectories["matern_mean"] = tuned_trajectory(library, initial, start, False)
        trajectories["matern_integrated"] = tuned_trajectory(library, initial, start, True)
        blocks.append({"library": name, "initial": initial, "trajectories": trajectories})
    observations = {"completed_trajectories": len(blocks)*len(ARMS),
                    "scheduled_slots": len(blocks)*len(ARMS)*HORIZON, "physical_measurements": 0}
    return {"start_id": start, "libraries": blocks, "observations": observations}


def main():
    request_path, response_path = map(Path, sys.argv[1:])
    request = json.loads(request_path.read_text())
    start = request["inputs"]["start"]
    if request["schema_version"] != 1 or type(start) is not int or not 0 <= start < START_COUNT:
        raise ValueError("Invalid matched start input.")
    dataset = OUTPUT / "fresh-d.npz"
    with threadpool_limits(limits=1):
        if start == 0 and not dataset.exists():
            stage(preflight())
        manifest = json.loads((OUTPUT / "manifest.json").read_text())
        names = [lib["id"] for lib in manifest["libraries"]]
        with np.load(dataset, allow_pickle=False) as data:
            response = run_block(data, names, start)
    response["measurement_id"] = request["measurement_id"]
    response_path.write_text(json.dumps(response, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
