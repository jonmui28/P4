"""Fit and seal structure forecasts using observed XRD only."""

import json
from pathlib import Path
import sys

import numpy as np
from scipy.linalg import cho_solve, solve_triangular
from scipy.spatial.distance import cdist, pdist
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
sys.path.insert(0, str(INPUT / "worker"))
from sd_policy import SIMPLEX, fit_representation, rms

CHECKPOINTS = (10, 20)
LENGTHS = sorted({*np.geomspace(0.05, 5.0, num=41), 1.0})
MODELS = ("fixed_rbf", "scale_rbf", "tuned_rbf", "tuned_matern32")


def kernel(distance_sq, kind, length):
    if kind == "rbf":
        return np.exp(-0.5 * distance_sq / length**2)
    distance = np.sqrt(3 * distance_sq) / length
    return (1 + distance) * np.exp(-distance)


def fit(training, encoded, kind, length):
    gram = kernel(training, kind, length)
    gram.flat[::len(gram) + 1] += 0.001
    factor = np.linalg.cholesky(gram)
    coefficients = cho_solve((factor, True), encoded)
    covariance = encoded.T @ coefficients / len(gram)
    covariance = (covariance + covariance.T) / 2
    output_factor = np.linalg.cholesky(covariance)
    profile_loss = (len(gram) * np.log(output_factor.diagonal()).sum()
                    + encoded.shape[1] * np.log(factor.diagonal()).sum())
    return profile_loss, coefficients, factor, covariance


def forecast(kind, lengths, train_sq, query_sq, encoded):
    candidates = ((fit(train_sq, encoded, kind, length), length) for length in lengths)
    (_, coefficients, factor, covariance), length = min(candidates, key=lambda item: (item[0][0], item[1]))
    cross = kernel(query_sq, kind, length)
    solved = solve_triangular(factor, cross.T, lower=True)
    variance = 1 - np.sum(solved**2, axis=0)
    if not np.isfinite(variance).all() or np.any(variance <= 0):
        raise ValueError("Nonpositive GP latent predictive variance.")
    return cross @ coefficients, variance, covariance, float(length)


def coordinates(x, scans, query):
    representation, audit, _ = fit_representation("pca", scans, seed=0)
    if audit["fallback"]:
        raise ValueError("Two-component PCA is rank deficient on an observed training fold.")
    scores = representation.encode(scans)
    feature_center = scores.mean(axis=0)
    feature_scale = rms(pdist(scores)) or 1.0
    composition_scale = rms(pdist(x)) or 1.0
    center = x.mean(axis=0)
    x = (x - center) / composition_scale
    query = (query - center) / composition_scale
    return (representation, feature_center, feature_scale, (scores - feature_center) / feature_scale,
            cdist(x, x, "sqeuclidean"), cdist(query, x, "sqeuclidean"))


def scale_from_observed_folds(x, scans):
    residuals = []
    for omitted in range(len(x)):
        keep = np.arange(len(x)) != omitted
        rep, center, scale, scores, train_sq, query_sq = coordinates(x[keep], scans[keep], x[[omitted]])
        mean, variance, covariance, _ = forecast("rbf", (1.0,), train_sq, query_sq, scores)
        target = (rep.encode(scans[[omitted]]) - center) / scale
        error = (target - mean).ravel() / np.sqrt(variance[0])
        whitened = solve_triangular(np.linalg.cholesky(covariance), error, lower=True)
        residuals.append(float(whitened @ whitened))
    multiplier = float(np.mean(residuals) / 2)
    if not np.isfinite(multiplier) or multiplier <= 0:
        raise ValueError("Invalid covariance multiplier from observed folds.")
    return multiplier


def predict_prefix(x, history, scans, reference):
    eligible = np.setdiff1d(np.arange(len(x)), history)
    train = x[history]
    rep, center, scale, scores, train_sq, query_sq = coordinates(train, scans, x[eligible])
    mean, variance, covariance, length = forecast("rbf", (1.0,), train_sq, query_sq, scores)
    if eligible.tolist() != reference["eligible"] or any(
        not np.allclose(actual, reference[key], rtol=1e-10, atol=1e-12)
        for key, actual in (("structure_mean", mean), ("scalar_latent_variance", variance),
                            ("output_covariance", covariance))
    ):
        raise ValueError("Fixed RBF does not reproduce the archived structure forecast.")
    multiplier = scale_from_observed_folds(train, scans)
    predictions = {
        "fixed_rbf": (mean, variance, covariance, length),
        "scale_rbf": (mean, variance, covariance * multiplier, length),
        "tuned_rbf": forecast("rbf", LENGTHS, train_sq, query_sq, scores),
        "tuned_matern32": forecast("matern32", LENGTHS, train_sq, query_sq, scores),
    }
    return {"checkpoint": len(history), "eligible": eligible.tolist(),
            "basis": rep.basis.tolist(), "origin": rep.origin.tolist(),
            "feature_center": center.tolist(), "feature_scale": scale,
            "loo_multiplier": multiplier,
            "forecasts": {key: {"mean": mu.tolist(), "variance": var.tolist(),
                                "covariance": cov.tolist(), "length": ell}
                          for key, (mu, var, cov, ell) in predictions.items()}}


def main():
    request_path, response_path = map(Path, sys.argv[1:])
    request = json.loads(request_path.read_text())
    start = request["inputs"]["start"]
    if request["schema_version"] != 1 or type(start) is not int or not 0 <= start < 12:
        raise ValueError("Invalid archived start.")
    controls = json.loads((INPUT / "baseline-controls.json").read_text())[str(start)]
    names = json.loads((INPUT / "manifest.json").read_text())["libraries"]
    libraries = []
    with np.load(INPUT / "replay.npz", allow_pickle=False) as data, threadpool_limits(limits=1):
        x = data["x2"] @ SIMPLEX
        histories, spectra = data["histories"], data["xrd"]
        for slot, name in enumerate(names):
            checkpoints = []
            for n in CHECKPOINTS:
                observed = histories[slot, start, :n]
                checkpoints.append(predict_prefix(x, observed, spectra[slot, observed], controls[name][str(n)]))
            libraries.append({"library": name, "checkpoints": checkpoints})
    response = {"measurement_id": request["measurement_id"], "start_id": start, "libraries": libraries,
                "observations": {"prediction_sets": len(libraries) * len(CHECKPOINTS),
                                 "new_acquisitions": 0, "physical_measurements": 0}}
    response_path.write_text(json.dumps(response, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
