"""Fit the nested property GPs and seal predicted-XRD decisions before scoring."""

from dataclasses import asdict
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from data import CHECKPOINTS, INPUT, START_COUNT, load_libraries

sys.path.insert(0, str(INPUT / "worker"))
from prior_fit import fit_prefix
from sd_policy import fit_property


RATIOS = tuple(2 ** (step / 2) for step in range(-4, 5))


def weighted(composition, features, ratio):
    scale = np.sqrt(ratio)
    return np.column_stack((scale * composition, features / scale))


def nll(model, observed):
    normalized = (observed - model.location) / model.scale
    return float(0.5 * (normalized @ model.weights) + np.log(model.factor.diagonal()).sum())


def choice(model, eligible, query, incumbent):
    _, _, ei = model.acquisition(query, incumbent)
    return int(eligible[np.argmax(ei)])


def seal(library, history):
    original, eligible, query, incumbent = fit_prefix(library, history)
    observed = library.y[history]
    ridge = original.features.predict(query)
    composition = original.composition[history]
    features = original.features.observed(library.spectra[history])
    grid = {ratio: fit_property(weighted(composition, features, ratio), observed) for ratio in RATIOS}
    shared = original.properties
    for field in ("training", "factor", "weights", "length", "location", "scale"):
        if not np.allclose(getattr(shared, field), getattr(grid[1.0], field), rtol=0, atol=1e-12):
            raise ValueError(f"Ratio 1 failed the shared-scale nesting check: {field}.")
    losses = {ratio: nll(gp, observed) for ratio, gp in grid.items()}
    ratio = min(RATIOS, key=lambda value: (losses[value], abs(RATIOS.index(value) - 4), value))
    separate = grid[ratio]
    composition_only = fit_property(composition, observed)
    return {
        "history": history,
        "eligible": eligible,
        "composition": query,
        "incumbent": incumbent,
        "ridge_scores": ridge,
        "pca": asdict(original.features.representation),
        "pca_location": original.features.location,
        "pca_scale": original.features.scale,
        "ratio": ratio,
        "nll": list(losses.values()),
        "models": {key: asdict(value) for key, value in (
            ("shared", shared), ("separate", separate), ("composition", composition_only),
        )},
        "choices": {
            "shared_ridge": choice(shared, eligible, weighted(query, ridge, 1), incumbent),
            "separate_ridge": choice(separate, eligible, weighted(query, ridge, ratio), incumbent),
            "composition": choice(composition_only, eligible, query, incumbent),
        },
    }


def main():
    request_path, response_path = map(Path, sys.argv[1:])
    request = json.loads(request_path.read_text())
    start = request["inputs"]["start"]
    if request["schema_version"] != 1 or type(start) is not int or not 0 <= start < START_COUNT:
        raise ValueError("Invalid archived start.")
    libraries, _, histories = load_libraries()
    with threadpool_limits(limits=1):
        blocks = {name: [seal(libraries[name], history[:n]) for n in CHECKPOINTS]
                  for name, history in histories[str(start)].items()}
    response = {
        "measurement_id": request["measurement_id"], "start_id": start, "libraries": blocks,
        "observations": {"prefixes": sum(map(len, blocks.values())),
                         "new_acquisitions": 0, "physical_measurements": 0},
    }
    response_path.write_text(json.dumps(response, default=np.ndarray.tolist, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
