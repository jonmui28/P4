"""Run matched sequential exact-feature evaluations and sealed forecast replays."""

from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from scipy.linalg import cho_solve
from scipy.spatial.distance import cdist
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
INITIAL = 10
HORIZON = 20
STARTS = 12
LIBRARIES = 8
ARMS = ("composition", "matern_mean", "exact_pca", "exact_phase")
ORACLES = ARMS[2:]

sys.path.insert(0, str(INPUT / "worker"))
from generate import fingerprints
from sd_policy import SIMPLEX, fit_decision, fit_representation
from transfer_models import phase_map, property_values
from tuned_reference import GRID, grid_gram, kernel, point_ei, tune_likelihood


class PhaseCoordinates:
    """Embed the three fractions in two Euclidean coordinates on their simplex."""

    @staticmethod
    def encode(fractions):
        return fractions @ SIMPLEX


def fixture():
    manifest = json.loads((INPUT / "library-manifest.json").read_bytes())
    fixture_path = INPUT / "fixture.npz"
    if sha256(fixture_path.read_bytes()).hexdigest() != manifest["dataset_sha256"]:
        raise ValueError("The fixture digest differs from #26.")
    with np.load(fixture_path, allow_pickle=False) as data:
        x, q, scans, y, starts = (data[key] for key in ("x2", "q", "xrd", "y", "starts"))
    if (x.shape != (177, 3) or scans.shape != (LIBRARIES, 177, 281) or y.shape != (LIBRARIES, 177)
            or starts.shape != (LIBRARIES, STARTS, INITIAL)):
        raise ValueError("Incorrect #26 fixture dimensions.")
    patterns = fingerprints(q)
    fractions = []
    for index, lib in enumerate(manifest["libraries"]):
        phase = phase_map(x, int(lib["phase_seed"]))
        rebuilt_scans = phase @ patterns
        rebuilt_scans /= rebuilt_scans.sum(axis=1, keepdims=True)
        rebuilt_y = property_values(x, phase, int(lib["property_seed"]))[0]
        np.testing.assert_allclose(rebuilt_scans, scans[index], atol=1e-12, rtol=0)
        np.testing.assert_allclose(rebuilt_y, y[index], atol=1e-10, rtol=0)
        fractions.append(phase)
    return manifest, x @ SIMPLEX, scans, y, starts, fractions


def forecast_scores(model, query, observed_codes, incumbent):
    training = model.features.training_x
    training_sq = cdist(training, training, "sqeuclidean")
    query_sq = cdist(query, training, "sqeuclidean")
    index = tune_likelihood(training_sq, observed_codes, "matern32")
    length, _ = GRID[index]
    factor = np.linalg.cholesky(grid_gram(training_sq, "matern32")[index])
    weights = cho_solve((factor, True), observed_codes)
    forecast = kernel(query_sq, "matern32", length) @ weights
    return forecast, point_ei(model.properties, query, forecast, incumbent)


def pca_model(x, scans, y, history):
    basis, audit, _ = fit_representation("pca", scans[history], seed=0)
    if audit["fallback"]:
        raise ValueError("The observed spectra cannot fit two PCA scores.")
    return fit_decision(x, history, y[history], scans[history], basis)


def eligible(history, size):
    mask = np.ones(size, dtype=bool)
    mask[history] = False
    return np.flatnonzero(mask)


def choose(candidates, scores):
    if not np.isfinite(scores).all():
        raise ValueError("Nonfinite expected improvement.")
    return int(candidates[np.argmax(scores)])


def phase_model(x, fractions, y, history):
    return fit_decision(x, history, y[history], fractions[history], PhaseCoordinates())


def exact_trajectory(x, scans, fractions, y, initial, arm):
    history = initial.copy()
    for _ in range(INITIAL, HORIZON):
        candidates = eligible(history, len(x))
        if arm == "exact_pca":
            model = pca_model(x, scans, y, history)
            features = scans[candidates]
        else:
            model = phase_model(x, fractions, y, history)
            features = fractions[candidates]
        scores = model.score(candidates, float(y[history].max()), query_scans=features)[2]
        history.append(choose(candidates, scores))
    return history


def fixed_history(x, scans, fractions, y, history):
    candidates = eligible(history, len(x))
    pca = pca_model(x, scans, y, history)
    incumbent = float(y[history].max())
    query = pca.composition[candidates]
    observed = pca.features.observed(scans[history])
    forecast, predicted_ei = forecast_scores(pca, query, observed, incumbent)
    actual = pca.features.observed(scans[candidates])
    exact_ei = point_ei(pca.properties, query, actual, incumbent)
    phase = phase_model(x, fractions, y, history)
    phase_ei = phase.score(candidates, incumbent, query_scans=fractions[candidates])[2]

    # Learn an affine map from observed exact scores and score unseen reconstruction.
    coeff, _, rank, _ = np.linalg.lstsq(np.column_stack((np.ones(len(history)), observed)), fractions[history], rcond=None)
    if rank != 3:
        raise ValueError("The observed affine PCA coordinates do not span the phase simplex.")
    reconstructed = np.column_stack((np.ones(len(candidates)), actual)) @ coeff
    pca_distance = cdist(actual, observed)
    phase_distance = cdist(phase.features.observed(fractions[candidates]), phase.features.observed(fractions[history]))
    return {
        "seen": len(history),
        "choices": dict(zip(ARMS[1:], (choose(candidates, ei) for ei in (predicted_ei, exact_ei, phase_ei)), strict=True)),
        "forecast_rmse": float(np.sqrt(np.mean((forecast - actual) ** 2))),
        "max_fraction_reconstruction_error": float(np.max(np.abs(reconstructed - fractions[candidates]))),
        "feature_distance_rmse": float(np.sqrt(np.mean((pca_distance - phase_distance) ** 2))),
    }


def run_block(start):
    manifest, x, spectra, targets, starts, phases = fixture()
    controls = json.loads((INPUT / "controls.json").read_bytes())["blocks"][start]
    results = []
    for index, (lib, control) in enumerate(zip(manifest["libraries"], controls, strict=True)):
        initial = starts[index, start].tolist()
        if control["library"] != lib["id"] or control["initial"] != initial:
            raise ValueError("The archived baseline uses different initial observations.")
        scans, fractions, y = spectra[index], phases[index], targets[index]
        trajectories = {arm: control[arm] for arm in ARMS[:2]}
        for arm in ORACLES:
            trajectories[arm] = exact_trajectory(x, scans, fractions, y, initial, arm)
        reference = control["matern_mean"]
        fixed = [fixed_history(x, scans, fractions, y, reference[:seen]) for seen in range(INITIAL, HORIZON)]
        if [row["choices"]["matern_mean"] for row in fixed] != reference[INITIAL:]:
            raise ValueError(f"Failed #26 forecast-choice parity at {lib['id']}, start {start}.")
        results.append({"library": lib["id"], "initial": initial, "trajectories": trajectories, "fixed": fixed})
    return results


def main():
    request_path, response_path = map(Path, sys.argv[1:])
    request = json.loads(request_path.read_bytes())
    start = request["inputs"]["start"]
    if request["schema_version"] != 1 or type(start) is not int or not 0 <= start < STARTS:
        raise ValueError("Invalid matched start request.")
    with threadpool_limits(limits=1):
        results = run_block(start)
    response = {"measurement_id": request["measurement_id"], "start": start, "libraries": results,
                "observations": {"trajectories": LIBRARIES * len(ARMS), "new_trajectories": LIBRARIES * len(ORACLES),
                                 "physical_measurements": 0}}
    response_path.write_text(json.dumps(response, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
