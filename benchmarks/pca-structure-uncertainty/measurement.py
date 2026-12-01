"""Seal expected-improvement decisions using only observed properties and spectra."""

import json
from pathlib import Path
import sys

import numpy as np
from scipy.linalg import cho_factor, cho_solve, solve_triangular
from scipy.spatial.distance import cdist
from scipy.special import ndtr, roots_hermitenorm
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
sys.path.insert(0, str(INPUT / "worker"))
from sd_policy import SIMPLEX, fit_decision, fit_representation

CHECKPOINTS = (10, 20)
ORDERS = (25, 15)


def score_distribution(feature_model, scans, query):
    train = feature_model.training_x
    encoded = feature_model.observed(scans)
    gram = np.exp(-0.5 * cdist(train, train, "sqeuclidean"))
    gram.flat[::len(train) + 1] += 0.001
    factor, lower = cho_factor(gram, lower=True)
    cross = np.exp(-0.5 * cdist(query, train, "sqeuclidean"))
    coefficients = cho_solve((factor, lower), encoded)
    scores = cross @ coefficients
    parity = float(np.max(np.abs(scores - feature_model.predict(query))))
    if parity > 1e-11:
        raise ValueError("Structure GP posterior mean differs from kernel ridge.")
    solved = solve_triangular(factor, cross.T, lower=lower)
    variance = 1 - np.sum(solved**2, axis=0)
    if np.any(variance <= 0):
        raise ValueError("Structure GP produced nonpositive latent variance.")
    covariance = encoded.T @ coefficients / len(train)
    covariance = (covariance + covariance.T) / 2
    np.linalg.cholesky(covariance)
    return scores, variance, covariance, parity


def integrated_ei(model, composition, scores, variance, covariance, incumbent, order):
    nodes, weights = roots_hermitenorm(order)
    standard_scores = np.column_stack((np.repeat(nodes, order), np.tile(nodes, order)))
    standard_weights = np.outer(weights, weights).ravel() / (2 * np.pi)
    shifts = standard_scores @ np.linalg.cholesky(covariance).T
    result = np.empty(len(composition))
    for start in range(0, len(composition), 12):
        block = slice(start, start + 12)
        features = scores[block, None, :] + np.sqrt(variance[block, None, None]) * shifts
        coordinates = np.broadcast_to(composition[block, None, :], features.shape)
        query = np.concatenate((coordinates, features), axis=2).reshape(-1, model.training.shape[1])
        _, _, improvement = model.acquisition(query, incumbent)
        result[block] = improvement.reshape(-1, order**2) @ standard_weights
    if not np.isfinite(result).all() or np.any(result < 0):
        raise ValueError("Invalid integrated improvement.")
    return result


def reference_ei(record, incumbent):
    mean, std = (np.array(record[key]) for key in ("mean", "std"))
    delta = mean - incumbent
    z = np.divide(delta, std, out=np.zeros_like(mean), where=std > 0)
    return np.where(std > 0, delta * ndtr(z) + std * np.exp(-0.5 * z**2) / np.sqrt(2 * np.pi),
                    np.maximum(delta, 0))


def predict_prefix(x, history, scans, y, reference):
    eligible = np.setdiff1d(np.arange(len(x)), history)
    representation, _, _ = fit_representation("pca", scans, seed=0)
    decision = fit_decision(x, history, y, scans, representation)
    incumbent = float(y.max())
    mu, std, direct_ei = decision.score(eligible, incumbent)
    if (eligible.tolist() != reference["eligible"]
            or not np.allclose(mu, reference["mean"], rtol=1e-10, atol=1e-12)
            or not np.allclose(std, reference["std"], rtol=1e-10, atol=1e-12)
            or np.argmax(direct_ei) != np.argmax(reference_ei(reference, incumbent))):
        raise ValueError("Ridge baseline does not reproduce the archived PCA posterior and next choice.")
    query = decision.composition[eligible]
    features = decision.features
    means, variance, covariance, parity = score_distribution(features, scans, query)
    improvements = {"ridge": direct_ei}
    for order in ORDERS:
        improvements[f"integrated_{order}"] = integrated_ei(
            decision.properties, query, means, variance, covariance, incumbent, order)
    return {"checkpoint": len(history), "eligible": eligible.tolist(),
            "choices": {key: int(eligible[np.argmax(ei)]) for key, ei in improvements.items()},
            "ei": {key: ei.tolist() for key, ei in improvements.items()},
            "gp_mean_parity_max_abs": parity,
            "structure_mean": means.tolist(), "scalar_latent_variance": variance.tolist(),
            "output_covariance": covariance.tolist(),
            "basis": representation.basis.tolist(), "origin": representation.origin.tolist(),
            "feature_center": features.location.tolist(), "feature_scale": features.scale}


def main():
    request_path, response_path = map(Path, sys.argv[1:])
    request = json.loads(request_path.read_text())
    start = request["inputs"]["start"]
    if request["schema_version"] != 1 or type(start) is not int or not 0 <= start < 12:
        raise ValueError("Invalid archived start.")
    controls = json.loads((INPUT / "pca-controls.json").read_text())[str(start)]
    names = json.loads((INPUT / "manifest.json").read_text())["libraries"]
    libraries = []
    with np.load(INPUT / "replay.npz", allow_pickle=False) as data, threadpool_limits(limits=1):
        x = data["x2"] @ SIMPLEX
        history, scans, y = data["histories"], data["xrd"], data["y"]
        for slot, name in enumerate(names):
            checkpoints = []
            for n in CHECKPOINTS:
                ids = history[slot, start, :n]
                checkpoints.append(predict_prefix(x, ids, scans[slot, ids], y[slot, ids], controls[name][str(n)]))
            libraries.append({"library": name, "checkpoints": checkpoints})
    response = {"measurement_id": request["measurement_id"], "start_id": start, "libraries": libraries,
                "observations": {"prediction_sets": len(libraries) * len(CHECKPOINTS),
                                 "new_acquisitions": 0, "physical_measurements": 0}}
    response_path.write_text(json.dumps(response, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
