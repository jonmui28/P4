"""Choose by predicted spectra or observed-only inferred XRD regimes."""

from dataclasses import asdict
import json
from pathlib import Path
import sys

import numpy as np
from scipy.cluster.hierarchy import cut_tree, linkage
from scipy.linalg import cho_solve, solve_triangular
from scipy.spatial.distance import cdist, pdist, squareform
from threadpoolctl import threadpool_limits

from forecast_reference import INPUT, LENGTHS, SIMPLEX, archive, context, features, forecast, weights
from ei_reference import reference_ei
from sd_policy import NUGGET, PropertyModel, fit_property, matern, rms


STARTS = 48
BATCH_SIZE = 4
INITIAL = 10
HORIZON = 60
REGIMES = 3
STRUCTURE_LENGTHS = (0.25, 0.5, 1.0, 2.0, 4.0)
STRUCTURE_WEIGHTS = (0.1, 0.25, 0.5, 0.75)
POLICIES = ("composition", "spectrum", "regime")


def train_mixture(base, kernels, observed_y):
    target = (observed_y - base.location) / base.scale
    comp = matern(squareform(pdist(base.training)), base.length)
    best = {"weight": 0.0, "spectral_length": None, "factor": base.factor, "coefficients": base.weights}
    loss = 0.5 * (target @ base.weights) + np.log(base.factor.diagonal()).sum()
    for length, matrix in kernels:
        for weight in STRUCTURE_WEIGHTS:
            kernel = (1 - weight) * comp + weight * matrix
            kernel.flat[::len(kernel) + 1] += NUGGET
            factor = np.linalg.cholesky(kernel)
            alpha = cho_solve((factor, True), target)
            new_loss = 0.5 * (target @ alpha) + np.log(factor.diagonal()).sum()
            if new_loss < loss - 1e-12:
                loss = new_loss
                best = {"weight": weight, "spectral_length": length, "factor": factor, "coefficients": alpha}
    return best


def composition_fit(x, history, y):
    observed = x[history]
    center, scale = observed.mean(axis=0), rms(pdist(observed))
    fit = fit_property((observed - center) / scale, y)
    return {"center": center, "scale": scale, "base": asdict(fit), "incumbent": float(y.max()), "additive": {}}


def spectral_fit(base, spectra, y):
    distances = pdist(spectra)
    scale = rms(distances)
    grid = [] if scale == 0 else [(n, matern(squareform(distances / scale), n)) for n in STRUCTURE_LENGTHS]
    return {**train_mixture(base, grid, y), "scale": scale}


def regime_fit(base, spectra, y, query):
    groups = cut_tree(linkage(spectra, method="ward"), n_clusters=[REGIMES]).ravel()
    if len(set(groups)) != REGIMES:
        raise ValueError("Could not fit three observed spectrum groups.")
    centers = np.array([spectra[groups == index].mean(axis=0) for index in range(REGIMES)])
    same_regime = np.equal.outer(groups, groups).astype(float)
    fit = train_mixture(base, [(None, same_regime)], y)
    labels = np.eye(REGIMES)[groups]
    distances = cdist(base.training, base.training, "sqeuclidean")
    losses = [np.mean(np.sum((weights(distances, n, loo=True) @ labels - labels)**2, axis=1)) for n in LENGTHS]
    band = LENGTHS[int(np.argmin(losses))]
    probabilities = weights(cdist(query, base.training, "sqeuclidean"), band) @ labels
    return {"fit": fit, "groups": groups, "centers": centers, "band": band, "predicted": probabilities.argmax(axis=1)}


def regime_scores(query, base, incumbent, regime, query_groups):
    fit = regime["fit"]
    if fit["weight"] == 0:
        return base.acquisition(query, incumbent)
    cross = (1 - fit["weight"]) * matern(cdist(query, base.training), base.length)
    cross += fit["weight"] * np.equal.outer(query_groups, regime["groups"])
    mean = base.location + base.scale * (cross @ np.asarray(fit["coefficients"]))
    solved = solve_triangular(np.asarray(fit["factor"]), cross.T, lower=True)
    std = base.scale * np.sqrt(np.maximum(1 - np.sum(solved**2, axis=0), 0))
    return mean, std, reference_ei({"mean": mean, "std": std}, incumbent)


def fixed_records(x, scans, y):
    blocks = json.loads((INPUT / "sealed-fits.json").read_text())
    results = []
    for block in blocks:
        history = block["history"]
        observed = scans[history]
        eligible, query, base, _, incumbent = context(block, x)
        spectral = forecast(block, x, observed)
        refit = {"history": history, "start": block["start"], "sealed": composition_fit(x, history, y[history])}
        refit["sealed"]["additive"]["spectral"] = spectral_fit(PropertyModel(**refit["sealed"]["base"]), observed, y[history])
        rebuilt = forecast(refit, x, observed)
        if rebuilt["choice"] != spectral["choice"] or not np.allclose(rebuilt["ei"], spectral["ei"], atol=1e-9, rtol=0):
            raise ValueError("Sequential spectral fitter differs from the frozen #35 rule.")
        regime = regime_fit(base, observed, y[history], query)
        mean, std, ei = regime_scores(query, base, incumbent, regime, regime["predicted"])
        results.append({"start": block["start"], "history": history, "eligible": eligible, "forecast": spectral,
                        "regime": regime, "regime_mean": mean, "regime_std": std, "regime_ei": ei,
                        "regime_choice": int(eligible[np.argmax(ei)])})
    return results


def trajectory(x, scans, truth, start, initial, policy):
    history = list(initial)
    data = [{"candidate": i, "property": float(truth[i])} for i in history]
    while len(history) < HORIZON:
        y = truth[history]
        saved = composition_fit(x, history, y)
        eligible, query, base, incumbent = query_context(saved, x, history)
        metadata = {}
        if policy == "spectrum":
            observed = scans[history]
            saved["additive"]["spectral"] = spectral_fit(base, observed, y)
            record = forecast({"start": start, "history": history, "sealed": saved}, x, observed)
            ei = record["ei"]
            metadata = {"structure_weight": saved["additive"]["spectral"]["weight"], "bandwidth": record["length"]}
        elif policy == "regime":
            regime = regime_fit(base, scans[history], y, query)
            _, _, ei = regime_scores(query, base, incumbent, regime, regime["predicted"])
            metadata = {"structure_weight": regime["fit"]["weight"], "bandwidth": regime["band"]}
        else:
            _, _, ei = base.acquisition(query, incumbent)
        pick = int(eligible[np.argmax(ei)])
        history.append(pick)
        data.append({"candidate": pick, "property": float(truth[pick]), "ei": float(np.max(ei)), **metadata})
    return data


def query_context(saved, x, history):
    eligible = np.setdiff1d(np.arange(len(x)), history)
    query = (x[eligible] - saved["center"]) / saved["scale"]
    return eligible, query, PropertyModel(**saved["base"]), saved["incumbent"]


def main():
    in_path, out_path = map(Path, sys.argv[1:])
    request = json.loads(in_path.read_text())
    batch = request["inputs"]["batch"]
    if request["schema_version"] != 1 or type(batch) is not int or not 0 <= batch < STARTS // BATCH_SIZE:
        raise ValueError("Invalid replay block.")
    starts = json.loads((INPUT / "start-schedule.json").read_text())
    blocks = []
    with archive() as data, threadpool_limits(limits=1):
        x, scans, y = data["x2"] @ SIMPLEX, features(data["x1"]), data["y"]
        fixed = fixed_records(x, scans, y) if batch == 0 else []
        for start in range(batch * BATCH_SIZE, (batch + 1) * BATCH_SIZE):
            initial = starts[start]
            blocks.append({"start": start, "initial": initial,
                           "traces": {arm: trajectory(x, scans, y, start, initial, arm) for arm in POLICIES}})
    count = len(blocks) * len(POLICIES)
    response = {"measurement_id": request["measurement_id"], "batch": batch, "fixed": fixed, "blocks": blocks,
                "observations": {"trajectories": count, "archived_slots": count * HORIZON, "physical_measurements": 0}}
    out_path.write_text(json.dumps(response, allow_nan=False, default=np.ndarray.tolist) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
