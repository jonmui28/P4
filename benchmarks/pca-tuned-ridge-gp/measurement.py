"""Compare observed-only structure tuning and seal matched EI choices."""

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
from sd_policy import SIMPLEX, fit_decision, fit_representation, rms
from ei_reference import integrated_ei, reference_ei

CHECKPOINTS = (10, 20)
KERNELS = ("rbf", "matern32")
LENGTHS = sorted({*np.geomspace(0.05, 5.0, num=21), 1.0})
RATIOS = (1e-5, 1e-4, 0.001, 0.01, 0.1)
GRID = [(length, ratio) for length in LENGTHS for ratio in RATIOS]
GRID_LENGTHS, GRID_RATIOS = np.asarray(GRID).T
ARMS = ("fixed_ridge", *(f"{kernel}_{mode}" for kernel in KERNELS
                         for mode in ("cv", "gp_mean", "gp_integrated")))
FORECASTS = ("fixed_ridge", *(f"{kernel}_{mode}" for kernel in KERNELS for mode in ("cv", "gp_mean")))


def kernel(distance_sq, kind, length):
    if kind == "rbf":
        return np.exp(-0.5 * distance_sq / length**2)
    radius = np.sqrt(3 * distance_sq) / length
    return (1 + radius) * np.exp(-radius)


def grid_gram(training, kind):
    gram = kernel(training[None, :, :], kind, GRID_LENGTHS[:, None, None])
    diagonal = np.arange(len(training))
    gram[:, diagonal, diagonal] += GRID_RATIOS[:, None]
    return gram


def loo_data(x, scans):
    folds = []
    for omitted in range(len(x)):
        keep = np.arange(len(x)) != omitted
        fold_x, fold_scans = x[keep], scans[keep]
        rep, audit, _ = fit_representation("pca", fold_scans, seed=0)
        if audit["fallback"]:
            raise ValueError("Rank-deficient PCA fold.")
        fs = rep.encode(fold_scans)
        fs_center, fs_scale = fs.mean(axis=0), rms(pdist(fs)) or 1.0
        encoded = (fs - fs_center) / fs_scale
        target = (rep.encode(scans[[omitted]]) - fs_center) / fs_scale
        x_center, x_scale = fold_x.mean(axis=0), rms(pdist(fold_x)) or 1.0
        train, query = (fold_x - x_center) / x_scale, (x[[omitted]] - x_center) / x_scale
        folds.append((cdist(train, train, "sqeuclidean"), cdist(query, train, "sqeuclidean"), encoded, target))
    return folds


def tune_cv(folds, kind):
    error = np.zeros(len(GRID))
    for train, query, encoded, target in folds:
        matrices = grid_gram(train, kind)
        weights = np.linalg.solve(matrices, np.broadcast_to(encoded, (len(GRID), *encoded.shape)))
        cross = kernel(query[None, :, :], kind, GRID_LENGTHS[:, None, None])
        error += np.mean(((cross @ weights) - target)**2, axis=(1, 2))
    return np.argmin(error)


def tune_likelihood(train, encoded, kind):
    matrices = grid_gram(train, kind)
    weights = np.linalg.solve(matrices, np.broadcast_to(encoded, (len(GRID), *encoded.shape)))
    covariance = encoded.T @ weights / len(encoded)
    covariance = (covariance + np.swapaxes(covariance, 1, 2)) / 2
    sign1, log_cov = np.linalg.slogdet(covariance)
    sign2, log_gram = np.linalg.slogdet(matrices)
    loss = 0.5 * (len(encoded) * log_cov + encoded.shape[1] * log_gram)
    if not np.all((sign1 > 0) & (sign2 > 0) & np.isfinite(loss)):
        raise ValueError("Invalid profiled likelihood.")
    return np.argmin(loss)


def point_ei(model, query, score_mean, incumbent):
    return model.acquisition(np.column_stack((query, score_mean)), incumbent)[2]


def predict_prefix(x, history, scans, y, reference):
    eligible = np.setdiff1d(np.arange(len(x)), history)
    rep, audit, _ = fit_representation("pca", scans, seed=0)
    if audit["fallback"]:
        raise ValueError("Rank-deficient PCA prefix.")
    decision = fit_decision(x, history, y, scans, rep)
    incumbent = float(y.max())
    mu, std, old_ei = decision.score(eligible, incumbent)
    if (eligible.tolist() != reference["eligible"]
            or not np.allclose(mu, reference["mean"], rtol=1e-10, atol=1e-12)
            or not np.allclose(std, reference["std"], rtol=1e-10, atol=1e-12)
            or np.argmax(old_ei) != np.argmax(reference_ei(reference, incumbent))):
        raise ValueError("Frozen PCA-plus-ridge reference differs.")
    features, property_gp = decision.features, decision.properties
    query = decision.composition[eligible]
    train = features.training_x
    encoded = features.observed(scans)
    train_sq, query_sq = cdist(train, train, "sqeuclidean"), cdist(query, train, "sqeuclidean")
    folds = loo_data(x[history], scans)
    forecasts = {"fixed_ridge": {"mean": features.predict(query).tolist(), "length": 1.0, "ratio": 0.001}}
    eis = {"fixed_ridge": old_ei}
    parity = {}
    for kind in KERNELS:
        cv_index = tune_cv(folds, kind)
        gp_index = tune_likelihood(train_sq, encoded, kind)
        matrices = grid_gram(train_sq, kind)
        length, ratio = GRID[cv_index]
        cv_mean = kernel(query_sq, kind, length) @ np.linalg.solve(matrices[cv_index], encoded)
        forecasts[f"{kind}_cv"] = {"mean": cv_mean.tolist(), "length": float(length), "ratio": ratio}
        eis[f"{kind}_cv"] = point_ei(property_gp, query, cv_mean, incumbent)
        length, ratio = GRID[gp_index]
        factor = np.linalg.cholesky(matrices[gp_index])
        coefficients = cho_solve((factor, True), encoded)
        cross = kernel(query_sq, kind, length)
        gp_mean = cross @ coefficients
        matched_ridge = cross @ np.linalg.solve(matrices[gp_index], encoded)
        parity[kind] = float(np.max(np.abs(gp_mean - matched_ridge)))
        if parity[kind] > 5e-9:
            raise ValueError("GP mean differs from identically tuned kernel ridge.")
        solved = solve_triangular(factor, cross.T, lower=True)
        variance = 1 - np.sum(solved**2, axis=0)
        if np.any(variance <= 0) or not np.isfinite(variance).all():
            raise ValueError("Invalid latent variance.")
        cov = encoded.T @ coefficients / len(encoded)
        cov = (cov + cov.T) / 2
        forecasts[f"{kind}_gp_mean"] = {"mean": gp_mean.tolist(), "variance": variance.tolist(),
                                        "covariance": cov.tolist(), "length": float(length), "ratio": ratio}
        eis[f"{kind}_gp_mean"] = point_ei(property_gp, query, gp_mean, incumbent)
        for order, policy in ((25, "gp_integrated"), (15, "gp_sensitivity")):
            eis[f"{kind}_{policy}"] = integrated_ei(property_gp, query, gp_mean, variance, cov, incumbent, order)
    return {"checkpoint": len(history), "eligible": eligible.tolist(), "gp_parity": parity,
            "basis": rep.basis.tolist(), "origin": rep.origin.tolist(),
            "feature_center": features.location.tolist(), "feature_scale": features.scale,
            "forecasts": forecasts,
            "choices": {key: int(eligible[np.argmax(ei)]) for key, ei in eis.items()},
            "ei": {key: ei.tolist() for key, ei in eis.items()}}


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
        histories, xrd, y = data["histories"], data["xrd"], data["y"]
        for slot, name in enumerate(names):
            checkpoints = []
            for n in CHECKPOINTS:
                ids = histories[slot, start, :n]
                checkpoints.append(predict_prefix(x, ids, xrd[slot, ids], y[slot, ids], controls[name][str(n)]))
            libraries.append({"library": name, "checkpoints": checkpoints})
    response = {"measurement_id": request["measurement_id"], "start_id": start, "libraries": libraries,
                "observations": {"prediction_sets": len(libraries) * len(CHECKPOINTS),
                                 "new_acquisitions": 0, "physical_measurements": 0}}
    response_path.write_text(json.dumps(response, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
