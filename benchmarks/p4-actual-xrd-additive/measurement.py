"""Fit both GPs on observed data and save them for actual-XRD evaluation."""

from dataclasses import asdict
import json
from pathlib import Path
import sys

import numpy as np
from scipy.linalg import cho_solve
from scipy.spatial.distance import pdist, squareform
from threadpoolctl import threadpool_limits

from data import CHECKPOINTS, INPUT, START_COUNT, load_libraries

sys.path.insert(0, str(INPUT / "worker"))
from generate import fingerprints
from sd_policy import NUGGET, SIMPLEX, fit_property, matern, rms
from transfer_models import phase_map, property_values


BATCH_SIZE = 3
WEIGHTS = (0.1, 0.25, 0.5, 0.75)
LENGTHS = (0.25, 0.5, 1.0, 2.0, 4.0)


def spectral_features(spectra):
    # Euclidean distance of square-root intensity profiles is proportional to Hellinger distance.
    return np.sqrt(spectra)


def objectives(library, seeds):
    if seeds is None:
        return {"measured": library.y}, None, {}
    phases = phase_map(library.x, int(seeds["phase_seed"]))
    original, structural, direct, _ = property_values(library.x, phases, int(seeds["property_seed"]))
    spectra = phases @ fingerprints(library.scan_axis)
    spectra /= spectra.sum(axis=1, keepdims=True)
    if (not np.allclose(original, library.y, rtol=0, atol=1e-11)
            or not np.allclose(spectra, library.spectra, rtol=0, atol=1e-11)):
        raise ValueError("Synthetic D exact generator did not reproduce the archive.")
    balanced = float(direct.std() / structural.std())
    return {"zero": direct, "balanced": direct + balanced * structural, "original": original}, phases, {
        "zero": 0.0, "balanced": balanced, "original": 1.0,
    }


def normalizer(x):
    return rms(pdist(x))


def fit_additive(base, composition_kernel, observed_features, target):
    distances = pdist(observed_features)
    scale = rms(distances)
    def nll(factor, coefficients):
        return float(0.5 * (target @ coefficients) + np.log(factor.diagonal()).sum())

    best = {"weight": 0.0, "spectral_length": None, "scale": scale,
            "factor": base.factor, "coefficients": base.weights}
    best_loss = nll(base.factor, base.weights)
    if scale > 0:
        grid = squareform(distances / scale)
        for length in LENGTHS:
            spectral_kernel = matern(grid, length)
            for weight in WEIGHTS:
                gram = (1 - weight) * composition_kernel + weight * spectral_kernel
                gram.flat[::len(gram) + 1] += NUGGET
                factor = np.linalg.cholesky(gram)
                coefficients = cho_solve((factor, True), target)
                loss = nll(factor, coefficients)
                if loss < best_loss - 1e-12:
                    best_loss = loss
                    best = {"weight": weight, "spectral_length": length, "scale": scale,
                            "factor": factor, "coefficients": coefficients}
    return best


def seal(history, x, y, observed_features):
    training = x[history]
    center, scale = training.mean(axis=0), normalizer(training)
    training = (training - center) / scale
    base = fit_property(training, y)
    target = (y - base.location) / base.scale
    composition_kernel = matern(squareform(pdist(training)), base.length)
    return {"incumbent": float(y.max()), "center": center, "scale": scale, "base": asdict(base),
            "additive": {name: fit_additive(base, composition_kernel, value, target)
                         for name, value in observed_features.items()}}


def main():
    request_path, response_path = map(Path, sys.argv[1:])
    request = json.loads(request_path.read_text())
    batch = request["inputs"]["batch"]
    if request["schema_version"] != 1 or type(batch) is not int or not 0 <= batch < START_COUNT // BATCH_SIZE:
        raise ValueError("Invalid retrospective block.")
    libraries, seeds, histories = load_libraries()
    blocks = []
    with threadpool_limits(limits=1):
        available = {name: objectives(lib, seeds.get(name)) for name, lib in libraries.items()}
        for start in range(batch * BATCH_SIZE, (batch + 1) * BATCH_SIZE):
            for name, history in histories[str(start)].items():
                library = libraries[name]
                x = library.x @ SIMPLEX
                variants, phases, scales = available[name]
                for n in CHECKPOINTS:
                    seen = history[:n]
                    features = {"spectral": spectral_features(library.spectra[seen])}
                    if phases is not None:
                        features["phase"] = phases[seen]
                    for condition, y in variants.items():
                        blocks.append({"start": start, "library": name, "history": seen, "condition": condition,
                                       "structural_multiplier": scales.get(condition),
                                       "sealed": seal(seen, x, y[seen], features)})
    response = {"measurement_id": request["measurement_id"], "batch": batch, "blocks": blocks,
                "observations": {"prefix_cases": len(blocks), "physical_measurements": 0, "new_acquisitions": 0}}
    response_path.write_text(json.dumps(response, allow_nan=False, default=np.ndarray.tolist) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
