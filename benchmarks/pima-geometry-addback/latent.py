"""Two-dimensional paired and masked encoders for measured-XRD replay."""

import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.spatial.distance import cdist

HIDDEN = 8
LATENT = 2
STEPS = 200
RATE = 0.01
L2 = 0.001


def standardize(values):
    center = np.mean(values, axis=0)
    scale = np.std(values, axis=0)
    return (values - center) / np.where(scale > 0, scale, 1)


def initialize(composition_size, spectrum_size, seed):
    rng = np.random.default_rng(seed)
    params = {}
    for name, fan_in, fan_out in (
        ("hidden", composition_size, HIDDEN), ("latent", HIDDEN, LATENT),
        ("property", LATENT, 1), ("spectral", spectrum_size, LATENT),
        ("decoder", LATENT, spectrum_size),
    ):
        limit = np.sqrt(6 / (fan_in + fan_out))
        params[f"w_{name}"] = rng.uniform(-limit, limit, (fan_in, fan_out))
        params[f"b_{name}"] = np.zeros(fan_out)
    return params


def encode(x, p):
    hidden = np.tanh(x @ p["w_hidden"] + p["b_hidden"])
    return hidden, hidden @ p["w_latent"] + p["b_latent"]


def loss_and_grad(x, y, scans, p, *, alignment=1.0, reconstruction=1.0):
    hidden, z = encode(x, p)
    prop_error = z @ p["w_property"] + p["b_property"] - y
    dp = (2 / prop_error.size) * prop_error
    grad = {"w_property": z.T @ dp, "b_property": dp.sum(axis=0)}
    dz = dp @ p["w_property"].T
    losses = {"property": float(np.mean(prop_error**2))}
    if scans is not None:
        spectral = scans @ p["w_spectral"] + p["b_spectral"]
        reconstruction_error = spectral @ p["w_decoder"] + p["b_decoder"] - scans
        branch_error = z - spectral
        dr = (2 * reconstruction / reconstruction_error.size) * reconstruction_error
        da = (2 * alignment / branch_error.size) * branch_error
        ds = dr @ p["w_decoder"].T - da
        dz += da
        grad.update(w_spectral=scans.T @ ds, b_spectral=ds.sum(axis=0),
                    w_decoder=spectral.T @ dr, b_decoder=dr.sum(axis=0))
        losses.update(alignment=alignment * float(np.mean(branch_error**2)),
                      reconstruction=reconstruction * float(np.mean(reconstruction_error**2)))
    dh = (dz @ p["w_latent"].T) * (1 - hidden**2)
    grad.update(w_latent=hidden.T @ dz, b_latent=dz.sum(axis=0),
                w_hidden=x.T @ dh, b_hidden=dh.sum(axis=0))
    penalty = 0.0
    for name, value in grad.items():
        if name.startswith("w_"):
            value += (2 * L2) * p[name]
            penalty += float(np.sum(p[name]**2))
    losses["penalty"] = L2 * penalty
    return losses, grad


def train(x, y, scans, spectrum_size, seed, *, alignment=1.0, reconstruction=1.0):
    params = initialize(x.shape[1], spectrum_size, seed)
    first = {name: np.zeros_like(value) for name, value in params.items()}
    second = {name: np.zeros_like(value) for name, value in params.items()}
    correction1, correction2 = 1.0, 1.0
    for _ in range(STEPS):
        _, grads = loss_and_grad(x, y, scans, params, alignment=alignment, reconstruction=reconstruction)
        correction1 *= 0.9
        correction2 *= 0.999
        for name, grad in grads.items():
            first[name] = 0.9 * first[name] + 0.1 * grad
            second[name] = 0.999 * second[name] + 0.001 * grad**2
            estimate = first[name] / (1 - correction1)
            variance = second[name] / (1 - correction2)
            params[name] -= RATE * estimate / (np.sqrt(variance) + 1e-8)
    losses, _ = loss_and_grad(x, y, scans, params, alignment=alignment, reconstruction=reconstruction)
    if not np.isfinite(list(losses.values())).all():
        raise ValueError("Nonfinite shared-latent fit.")
    return params, losses


def gp_predict(observed, query, y):
    gram = np.exp(-0.5 * cdist(observed, observed, "sqeuclidean"))
    gram.flat[::len(y) + 1] += 0.01
    factor = cho_factor(gram)
    weights = cho_solve(factor, y)
    cross = np.exp(-0.5 * cdist(query, observed, "sqeuclidean"))
    mean = (cross @ weights).ravel()
    variance = np.maximum(1 - np.sum(cross * cho_solve(factor, cross.T).T, axis=1), 0)
    return mean, np.sqrt(variance)


def predict(x, query_x, y, scans, spectrum_size, seed, *, alignment=1.0, reconstruction=1.0):
    center = x.mean(axis=0)
    scale = x.std(axis=0)
    scale = np.where(scale > 0, scale, 1)
    observed = (x - center) / scale
    query = (query_x - center) / scale
    y_standard = standardize(y[:, None])
    scan_standard = standardize(scans) if scans is not None else None
    p, losses = train(observed, y_standard, scan_standard, spectrum_size, seed,
                      alignment=alignment, reconstruction=reconstruction)
    _, z = encode(observed, p)
    _, query_z = encode(query, p)
    z_center, z_scale = z.mean(axis=0), z.std(axis=0)
    z_scale = np.where(z_scale > 0, z_scale, 1)
    mean, std = gp_predict((z - z_center) / z_scale, (query_z - z_center) / z_scale, y_standard)
    y_scale = float(y.std()) or 1.0
    return float(y.mean()) + y_scale * mean, y_scale * std, losses
