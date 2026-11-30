"""Deterministic acquisition policies with access limited to acquired observations."""

import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.spatial.distance import cdist, pdist
from scipy.special import ndtr


def matern52(distance):
    scaled = np.sqrt(5.0) * distance
    return (1.0 + scaled + scaled**2 / 3.0) * np.exp(-scaled)


def gp_projection(distance_to_acquired, acquired, centered, nugget):
    cross_covariance = matern52(distance_to_acquired)
    train_covariance = cross_covariance[acquired] + nugget * np.eye(len(acquired))
    factor = cho_factor(train_covariance, lower=True)
    return cross_covariance @ cho_solve(factor, centered), cross_covariance, factor


def expected_improvement(mean, standard_deviation, incumbent):
    gain = mean - incumbent
    positive = standard_deviation > 0
    z = np.divide(gain, standard_deviation, out=np.zeros_like(gain), where=positive)
    return np.where(positive, gain * ndtr(z) + standard_deviation * np.exp(-0.5 * z**2) / np.sqrt(2.0 * np.pi),
                    np.maximum(gain, 0.0))


def run_policy(compositions, distances, starts, measure, *, use_xrd):
    acquired = []
    properties = []
    spectra = []
    trajectory = []
    for index in starts:
        value, spectrum = measure(index)
        acquired.append(index)
        properties.append(value)
        if use_xrd:
            spectra.append(spectrum)
        trajectory.append({"candidate_index": index, "x2": compositions[index].tolist(),
                           "y": value, "x1": spectrum.tolist() if use_xrd else None})
    for _ in range(14):
        composition_distance = distances[:, acquired] / 0.25
        embedded = None
        training_distances = composition_distance
        if use_xrd:
            spectral_rows = np.asarray(spectra)
            spectral_mean = spectral_rows.mean(axis=0)
            embedded, _, _ = gp_projection(composition_distance, acquired, spectral_rows - spectral_mean, 1e-4)
            embedded += spectral_mean
            training_distances = np.hypot(composition_distance, cdist(embedded, embedded[acquired]) / 0.50)

        values = np.asarray(properties)
        offset, scale = values.mean(), max(values.std(), 1e-8)
        standardized = (values - offset) / scale
        pred, cross, factor = gp_projection(training_distances, acquired, standardized, 1e-6)
        variance = 1.0 - np.einsum("ij,ji->i", cross, cho_solve(factor, cross.T))
        std = np.sqrt(np.maximum(variance, 0.0))
        ei = expected_improvement(pred, std, standardized.max())
        eligible = np.ones(len(compositions), dtype=bool)
        eligible[acquired] = False
        index = int(np.argmax(np.where(eligible, ei, -np.inf)))
        value, spectrum = measure(index)
        row = {"candidate_index": index, "x2": compositions[index].tolist(), "y": value,
               "x1": spectrum.tolist() if use_xrd else None,
               "predicted_mean": float(offset + scale * pred[index]),
               "predicted_std": float(scale * std[index]),
               "expected_improvement": float(scale * ei[index]),
               "acquisition_rank": 1, "eligible_candidates": int(eligible.sum())}
        row["prediction_error"] = value - row["predicted_mean"]
        if use_xrd:
            spectra.append(spectrum)
            row["spectral_prediction_rmse"] = float(np.sqrt(np.mean((embedded[index] - spectrum)**2)))
        acquired.append(index)
        properties.append(value)
        trajectory.append(row)

    best_so_far = np.maximum.accumulate(properties)
    for step, (row, best) in enumerate(zip(trajectory, best_so_far, strict=True), start=1):
        row.update(step=step, best_so_far=float(best), stage="initial" if step <= len(starts) else "adaptive")
    coverage = {"nearest_acquired_composition_distance_p10_p50_p90":
                np.quantile(distances[:, acquired].min(axis=1), [0.1, 0.5, 0.9]).tolist()}
    if use_xrd:
        coverage["acquired_spectral_cosine_distance_p50"] = float(np.median(pdist(spectra, metric="cosine")))
    return {"trajectory": trajectory, "coverage": coverage}
