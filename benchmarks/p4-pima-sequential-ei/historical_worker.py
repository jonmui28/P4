"""Sequential PIMA acquisition on archived Synthetic D libraries."""

from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np
from numpy.polynomial.hermite import hermgauss
from scipy.linalg import solve_triangular
from scipy.special import ndtr
import torch

import reference_model as reference
from measurement import INPUT


STARTS = 8
INITIAL = 10
TOTAL = 20
ARMS = ("mean_only", "integrated")


def read_json(name):
    return json.loads((INPUT / name).read_bytes())


@lru_cache
def nodes_and_weights(order):
    nodes, weights = hermgauss(order)
    offsets = np.stack(np.meshgrid(nodes, nodes, indexing="ij"), axis=-1).reshape(-1, 2)
    return np.sqrt(2.0) * offsets, np.outer(weights, weights).ravel() / np.pi


def average_ei(fit, centers, std, order):
    theta, factor, dual, comp_dist, observed_latents, incumbent = fit
    offsets, weights = nodes_and_weights(order)
    n_node = len(weights)
    amplitude = np.exp(theta[0])
    comp_dist = comp_dist * np.exp(-2 * theta[1])
    latent_precision = np.exp(-2 * theta[2])
    rows = []
    for first in range(0, len(centers), 24):
        block = slice(first, first + 24)
        queries = centers[block, None, :] + std[block, None, :] * offsets[None, :, :]
        difference = observed_latents[:, None, None, :] - queries[None, :, :, :]
        radius_sq = comp_dist[:, block, None] + np.sum(difference**2, axis=-1) * latent_precision
        kernel = (amplitude * np.exp(-np.sqrt(radius_sq))).reshape(len(dual), -1)
        delta = kernel.T @ dual - incumbent
        projected = solve_triangular(factor[0], kernel, lower=True, check_finite=False)
        sigma = np.sqrt(np.maximum(amplitude - np.sum(projected**2, axis=0), 0.0))
        ratio = np.divide(delta, sigma, out=np.zeros_like(delta), where=sigma > 1e-12)
        ei = np.where(sigma > 1e-12, delta * ndtr(ratio) + sigma * np.exp(-0.5 * ratio**2) / np.sqrt(2 * np.pi),
                      np.maximum(delta, 0.0))
        rows.extend((np.maximum(ei, 0.0).reshape(-1, n_node) @ weights).tolist())
    return np.asarray(rows)


def fit_history(x, scans, values, history, seed, settings):
    measured_y = values[history]
    ys = reference.standardize(measured_y, measured_y)
    observed_only = np.zeros_like(scans)
    observed_only[history] = scans[history]
    constructor = reference.PIMA
    fitted = []

    def capture(*args, **kwargs):
        model = constructor(*args, **kwargs)
        fitted.append(model)
        return model

    with patch.object(reference, "PIMA", side_effect=capture):
        z, _ = reference.fit_latent(x, observed_only, ys, history, "pima_full", settings["reference_config"], seed,
                                    settings["epochs"])
    eligible = np.setdiff1d(np.arange(len(x)), history)
    forecast, fit = reference.gp_predict(x, z, history, eligible, ys, seed, settings["gp_restarts"], return_fit=True)
    return forecast, fit, z, eligible, fitted[0]


def integrated_scores(x, history, fitted, calibration):
    forecast, fit, z, eligible, model = fitted
    comp = reference.standardize(x, x[history])
    with torch.no_grad():
        raw_center, log_variance = model.encode(model.e2, torch.as_tensor(comp, dtype=torch.float32))
    raw_center = raw_center.numpy().astype(float)
    training_scale = np.maximum(raw_center[history].std(axis=0), 0.05)
    np.testing.assert_allclose(reference.standardize(raw_center, raw_center[history], 0.05), z, atol=1e-12)
    weight = (len(history) - INITIAL) / (TOTAL - INITIAL)
    multiplier = np.exp((1 - weight) * np.log(calibration["scale_at_10"]) + weight * np.log(calibration["scale_at_20"]))
    std = np.sqrt(multiplier) * np.exp(log_variance[eligible].numpy().astype(float) / 2) / training_scale
    if len(history) == INITIAL:
        np.testing.assert_allclose(average_ei(fit, z[eligible], np.zeros_like(std), 3), forecast[0],
                                   atol=2e-10, rtol=2e-9)
    primary = average_ei(fit, z[eligible], std, 25)
    check = average_ei(fit, z[eligible], std, 15)
    if np.argmax(primary) != np.argmax(check) or np.max(np.abs(primary - check)) > 0.005:
        primary = average_ei(fit, z[eligible], std, 61)
        check = average_ei(fit, z[eligible], std, 41)
        return primary, check, float(multiplier), 61
    return primary, check, float(multiplier), 25


def check_historical(start, settings):
    expected = read_json("reference-choices.json")[start]
    first = read_json("reference-manifest.json")["libraries"][0]
    archived = expected[first]["10"]
    with np.load(INPUT / "reference.npz", allow_pickle=False) as source:
        history = source["histories"][0, start, :INITIAL]
        values = source["y"][0]
        seed = int(np.random.SeedSequence([17292678, 0, start]).generate_state(1)[0])
        forecast, _, _, eligible, _ = fit_history(source["x2"], source["xrd"][0], values, history, seed, settings)
    if eligible.tolist() != archived["eligible"] or int(eligible[np.argmax(forecast[0])]) != archived["ei_choice"]:
        raise ValueError("Historical mean-only EI parity failed.")
    scale = max(float(values[history].std()), 1e-8)
    np.testing.assert_allclose(forecast[1] * scale + values[history].mean(), archived["mean"], atol=1e-8, rtol=1e-6)
    np.testing.assert_allclose(forecast[2] * scale, archived["std"], atol=1e-8, rtol=1e-6)


def run_library(x, scans, values, initial, seed, name, settings, calibration):
    if len(np.unique(initial)) != INITIAL or np.ptp(values) <= 0:
        raise ValueError("Invalid start or library property range.")
    optimum = float(np.max(values))
    scale = float(np.ptp(values))
    histories = {arm: initial.copy() for arm in ARMS}
    regrets = {arm: [100 * (optimum - float(np.max(values[initial]))) / scale] for arm in ARMS}
    diagnostics = []
    for _ in range(INITIAL, TOTAL):
        choices = {}
        fits = {}
        common_history = np.array_equal(*histories.values())
        for arm in ARMS:
            history = histories[arm]
            key = tuple(history)
            if key not in fits:
                fits[key] = fit_history(x, scans, values, history, seed, settings)
            forecast, _, _, eligible, _ = fits[key]
            if arm == "mean_only":
                choices[arm] = int(eligible[np.argmax(forecast[0])])
                continue
            scores, check, multiplier, order = integrated_scores(x, history, fits[key], calibration)
            if not np.isfinite(scores).all() or not np.isfinite(check).all():
                raise ValueError("Nonfinite expected improvement.")
            chosen = int(np.argmax(scores))
            sensitivity_choice = int(np.argmax(check))
            choices[arm] = int(eligible[chosen])
            diagnostics.append({"n": len(history), "common_history": common_history,
                                "local_mean_choice": int(eligible[np.argmax(forecast[0])]),
                                "quadrature_check_choice": int(eligible[sensitivity_choice]),
                                "quadrature_score_loss_at_check_choice": float(scores[chosen] - scores[sensitivity_choice]),
                                "quadrature_max_abs_score_delta": float(np.max(np.abs(scores - check))),
                                "quadrature_order": order,
                                "variance_multiplier": multiplier})
        for arm in ARMS:
            histories[arm] = np.append(histories[arm], choices[arm])
            best = float(np.max(values[histories[arm]]))
            regrets[arm].append(100 * (optimum - best) / scale)
    return {"library": name, "seed": seed, "scale": scale, "optimum": optimum,
            "paths": {arm: {"indices": histories[arm].tolist(), "regret_pp": regrets[arm],
                            "observed_y": values[histories[arm]].tolist()} for arm in ARMS}, "diagnostics": diagnostics}


def main():
    request_path, response_path = map(Path, sys.argv[1:])
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    request = json.loads(request_path.read_bytes())
    start = request["inputs"]["start"]
    if request["schema_version"] != 1 or type(start) is not int or not 0 <= start < STARTS:
        raise ValueError("Invalid matched start request.")
    settings = read_json("legacy-controls.json")["config"]
    calibration = read_json("calibration.json")
    manifest = read_json("validation-manifest.json")
    frozen_rows = read_json("replay-rows.json")["validation"]
    for name in ("validation.npz", "reference.npz"):
        if sha256((INPUT / name).read_bytes()).hexdigest() != calibration["inputs_sha256"][name]:
            raise ValueError(f"Pinned archive changed: {name}.")
    check_historical(start, settings)
    trajectories = []
    with np.load(INPUT / "validation.npz", allow_pickle=False) as source:
        x, spectra, y, histories = (source[key] for key in ("x2", "xrd", "y", "histories"))
        for slot, library in enumerate(manifest["libraries"]):
            name = library["id"]
            initial = histories[slot, start, :INITIAL]
            if initial.tolist() != frozen_rows[name][start]["10"]["observed"]:
                raise ValueError(f"Archived start does not match the frozen manifest for {name}.")
            seed = int(np.random.SeedSequence([17292678, slot, start]).generate_state(1)[0])
            trajectories.append(run_library(x, spectra[slot], y[slot], initial, seed, name, settings, calibration))
    response = {"measurement_id": request["measurement_id"], "start": start, "trajectories": trajectories,
                "historical_parity": True, "zero_variance_parity_pairs": len(trajectories),
                "worker_environment": {"python": sys.version.split()[0], "torch": torch.__version__, "numpy": np.__version__},
                "observations": {"paired_trajectories": len(trajectories), "adaptive_slots": 2 * len(trajectories) * (TOTAL - INITIAL),
                                 "physical_measurements": 0}}
    response_path.write_text(json.dumps(response, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main()
