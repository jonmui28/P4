"""History-only spectral features and a shared deterministic BO policy."""

from dataclasses import dataclass
from itertools import permutations
import warnings

import numpy as np
from scipy.linalg import cho_factor, cho_solve, solve_triangular
from scipy.optimize import minimize_scalar, nnls
from scipy.spatial.distance import cdist, pdist
from scipy.special import ndtr
from sklearn.decomposition import NMF
from sklearn.exceptions import ConvergenceWarning

SIMPLEX = np.array([[1, 1], [-1, 1], [0, -2]]) / np.sqrt([2, 6])
RESTARTS = 20
NEAR_BEST = 0.01
GEOMETRY_THRESHOLD = 0.10
NUGGET = 1e-6


def rms(values):
    return float(np.sqrt(np.mean(np.square(values))))


@dataclass
class Representation:
    method: str
    origin: np.ndarray | None = None
    basis: np.ndarray | None = None

    def encode(self, scans):
        if self.basis is None:
            return np.zeros((len(scans), 2))
        if self.method == "pca":
            return (scans - self.origin) @ self.basis.T
        weights = np.stack([nnls(self.basis.T, scan, maxiter=300)[0] for scan in scans])
        totals = weights.sum(axis=1, keepdims=True)
        fractions = np.divide(weights, totals, out=np.full_like(weights, 1 / 3), where=totals > 0)
        return fractions @ SIMPLEX


def align_basis(basis, previous):
    if previous is None:
        order = sorted(range(3), key=lambda index: tuple(basis[index]))
        return basis[order], None
    choices = []
    for order in permutations(range(3)):
        aligned = basis[list(order)]
        choices.append((float(np.sum(np.linalg.norm(aligned - previous, axis=1))), order))
    choices.sort()
    best, order = choices[0]
    return basis[list(order)], choices[1][0] - best


def fit_representation(method, scans, seed, previous=None):
    audit = {"fallback": False, "restart_geometry_rms": 0.0, "nonconverged_restarts": 0}
    if method == "pca":
        origin = scans.mean(axis=0)
        _, singular, basis = np.linalg.svd(scans - origin, full_matrices=False)
        if singular[1] <= 1e-10 * max(1.0, singular[0]):
            audit["fallback"] = True
            return Representation(method), audit, None
        return Representation(method, origin, basis[:2]), audit, None
    if method != "nmf":
        raise ValueError(f"Unknown spectral representation {method!r}.")
    if np.linalg.matrix_rank(scans, tol=1e-10) < 3:
        audit["fallback"] = True
        return Representation(method), audit, None
    fits = []
    rng = np.random.default_rng(seed)
    for restart in range(RESTARTS):
        estimator = NMF(n_components=3, init="random", solver="cd", max_iter=400, tol=1e-4,
                        random_state=int(rng.integers(2**32)))
        with warnings.catch_warnings(record=True) as notices:
            warnings.simplefilter("always", ConvergenceWarning)
            estimator.fit_transform(scans)
        audit["nonconverged_restarts"] += int(any(
            issubclass(notice.category, ConvergenceWarning) for notice in notices
        ))
        basis = estimator.components_
        totals = basis.sum(axis=1, keepdims=True)
        if (np.isfinite(estimator.reconstruction_err_) and np.all(np.isfinite(totals) & (totals > 0))
                and np.linalg.matrix_rank(basis, tol=1e-10) == 3):
            fits.append((float(estimator.reconstruction_err_), restart, basis / totals))
    if not fits:
        audit["fallback"] = True
        return Representation(method), audit, None
    fits.sort(key=lambda fit: (fit[0], fit[1]))
    loss, restart, basis = fits[0]
    selected_basis, gap = align_basis(basis, previous)
    selected = Representation(method, basis=selected_basis)
    distances = pdist(selected.encode(scans))
    normalized = distances / (rms(distances) or 1.0)
    other = None
    for candidate_loss, _, candidate_basis in fits[1:]:
        if candidate_loss - loss > max(NEAR_BEST * loss, 1e-12):
            break
        candidate = Representation(method, basis=align_basis(candidate_basis, selected_basis)[0])
        distances = pdist(candidate.encode(scans))
        disagreement = rms(distances / (rms(distances) or 1.0) - normalized)
        if disagreement > audit["restart_geometry_rms"]:
            audit["restart_geometry_rms"] = disagreement
            other = candidate
    audit.update(reconstruction_error=loss, restart=restart, alignment_gap=gap,
                 valid_restarts=len(fits), geometry_trigger=audit["restart_geometry_rms"] > GEOMETRY_THRESHOLD)
    return selected, audit, other if audit["geometry_trigger"] else None


@dataclass
class FeatureModel:
    representation: Representation
    location: np.ndarray
    scale: float
    training_x: np.ndarray
    coefficients: np.ndarray

    def observed(self, scans):
        return (self.representation.encode(scans) - self.location) / self.scale

    def predict(self, composition):
        kernel = np.exp(-0.5 * cdist(composition, self.training_x, "sqeuclidean"))
        return kernel @ self.coefficients


def fit_features(representation, x, measured_scans):
    encoded = representation.encode(measured_scans)
    location = encoded.mean(axis=0)
    scale = rms(pdist(encoded)) or 1.0
    gram = np.exp(-0.5 * cdist(x, x, "sqeuclidean"))
    gram.flat[::len(x) + 1] += 0.001
    weights = cho_solve(cho_factor(gram), (encoded - location) / scale)
    return FeatureModel(representation, location, scale, x, weights)


def matern(distances, length):
    radius = np.sqrt(5) * distances / length
    return (1 + radius + radius**2 / 3) * np.exp(-radius)


@dataclass
class PropertyModel:
    training: np.ndarray
    factor: np.ndarray
    weights: np.ndarray
    length: float
    location: float
    scale: float

    def acquisition(self, query, incumbent):
        kernel = matern(cdist(query, self.training), self.length)
        mean = self.location + self.scale * (kernel @ self.weights)
        solved = solve_triangular(self.factor, kernel.T, lower=True)
        std = self.scale * np.sqrt(np.maximum(1 - np.sum(solved**2, axis=0), 0))
        improvement = mean - incumbent
        z = np.divide(improvement, std, out=np.zeros_like(mean), where=std > 0)
        ei = np.where(std > 0, improvement * ndtr(z) + std * np.exp(-0.5 * z**2) / np.sqrt(2 * np.pi),
                      np.maximum(improvement, 0))
        return mean, std, ei


def fit_property(training, observed):
    gaps = cdist(training, training)
    location = float(observed.mean())
    scale = float(observed.std()) or 1.0
    y = (observed - location) / scale

    def fit(log_length):
        kernel = matern(gaps, np.exp(log_length))
        kernel.flat[::len(y) + 1] += NUGGET
        factor = np.linalg.cholesky(kernel)
        weights = cho_solve((factor, True), y)
        nll = 0.5 * (y @ weights) + np.log(factor.diagonal()).sum()
        return float(nll), factor, weights

    lower, upper = np.log([0.03, 10.0])
    result = minimize_scalar(lambda value: fit(value)[0], bounds=(lower, upper),
                             method="bounded", options={"xatol": 1e-5})
    if not result.success:
        raise RuntimeError("Property-GP length-scale fit failed.")
    log_length = min((lower, float(result.x), upper), key=lambda value: fit(value)[0])
    _, factor, weights = fit(log_length)
    return PropertyModel(training, factor, weights, float(np.exp(log_length)), location, scale)


@dataclass
class DecisionModel:
    composition: np.ndarray
    properties: PropertyModel
    features: FeatureModel | None

    def score(self, eligible, incumbent, query_scans=None):
        coordinates = self.composition[eligible]
        if self.features is not None:
            feature_values = (self.features.predict(coordinates) if query_scans is None
                              else self.features.observed(query_scans))
            coordinates = np.column_stack((coordinates, feature_values))
        return self.properties.acquisition(coordinates, incumbent)


def fit_decision(composition, history, y, scans=None, representation=None):
    unit = rms(pdist(composition[history])) or 1.0
    x = (composition - composition[history].mean(axis=0)) / unit
    x_history = x[history]
    if representation is None:
        return DecisionModel(x, fit_property(x_history, y), None)
    features = fit_features(representation, x_history, scans)
    training = np.column_stack((x_history, features.observed(scans)))
    return DecisionModel(x, fit_property(training, y), features)
