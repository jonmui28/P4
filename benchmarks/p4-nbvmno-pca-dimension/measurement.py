"""Fit both PCA dimensions and both GP kernels using observed rows only."""

from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from scipy.spatial.distance import pdist
from threadpoolctl import threadpool_limits


ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
sys.path.insert(0, str(INPUT / "worker"))
from sd_policy import SIMPLEX, fit_property, rms


KERNELS = ("shared", "separate")
DIMENSIONS = (2, 3)
RATIOS = tuple(2 ** (step / 2) for step in range(-4, 5))
NB_FILE = "Nb_V_Mn_O_bandgap_exact300.npz"
NB_HASH = "ee15f4ae8ca27ed8ce104c7d21b3256fc839c4a2343b6618969d40d266f1ff62"


def measured_archive():
    locator = json.loads((INPUT / "archive-locator.json").read_text())
    relative = Path(locator["relative_home_directory"])
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("Invalid measured archive locator.")
    path = Path.home() / relative / NB_FILE
    if sha256(path.read_bytes()).hexdigest() != NB_HASH:
        raise ValueError("Nb–V–Mn–O archive checksum differs.")
    return np.load(path, allow_pickle=False)


def normalize_spectra(spectra):
    return spectra / spectra.sum(axis=1, keepdims=True)


def coordinates(composition, scores, ratio):
    scale = np.sqrt(ratio)
    return np.column_stack((composition * scale, scores / scale))


def fit_models(composition, features, y):
    grid = [fit_property(coordinates(composition, features, ratio), y) for ratio in RATIOS]
    standardized = (y - grid[4].location) / grid[4].scale
    losses = [float(0.5 * (standardized @ model.weights) + np.log(model.factor.diagonal()).sum()) for model in grid]
    chosen = min(range(len(grid)), key=lambda index: (losses[index], abs(index - 4), index))
    return {"shared": {"ratio": 1, "model": asdict(grid[4])},
            "separate": {"ratio": RATIOS[chosen], "model": asdict(grid[chosen])}}


def seal(start, history, x, scans, y):
    origin = scans.mean(axis=0)
    _, singular, basis = np.linalg.svd(scans - origin, full_matrices=False)
    threshold = 1e-10 * max(1.0, float(singular[0]))
    rank = int(np.count_nonzero(singular > threshold))
    if rank < 2:
        raise ValueError("Expected rank-two support for the frozen #29 baseline.")
    basis = basis[:min(3, rank)]
    comp_center = x[history].mean(axis=0)
    comp_unit = rms(pdist(x[history])) or 1.0
    composition = (x - comp_center) / comp_unit
    arms = {}
    for dimension in DIMENSIONS:
        if dimension > rank:
            continue
        scores = (scans - origin) @ basis[:dimension].T
        location = scores.mean(axis=0)
        unit = rms(pdist(scores)) or 1.0
        arms[str(dimension)] = {"center": location, "scale": unit,
                                "fits": fit_models(composition[history], (scores - location) / unit, y)}
    return {"start": start, "history": history, "incumbent": float(y.max()),
            "eligible": np.setdiff1d(np.arange(len(x)), history), "composition": composition,
            "rank": rank, "rank_threshold": threshold, "singular_values": singular,
            "third_variance_fraction": float(singular[2] ** 2 / np.sum(singular**2)),
            "origin": origin, "basis": basis, "dimensions": arms}


def main():
    request_path, response_path = map(Path, sys.argv[1:])
    request = json.loads(request_path.read_text())
    if request["schema_version"] != 1 or request["inputs"] != {"batch": 0}:
        raise ValueError("Invalid archived replay batch.")
    histories = json.loads((INPUT / "histories.json").read_text())
    with measured_archive() as archive, threadpool_limits(limits=1):
        x, scans, y = archive["x2"] @ SIMPLEX, archive["x1"], archive["y"]
        prefixes = []
        for item in histories:
            history = item["history"]
            prefixes.append(seal(item["start"], history, x, normalize_spectra(scans[history]), y[history]))
    response = {"measurement_id": request["measurement_id"], "prefixes": prefixes,
                "observations": {"prefixes": len(prefixes), "new_acquisitions": 0, "physical_measurements": 0}}
    response_path.write_text(json.dumps(response, allow_nan=False, default=np.ndarray.tolist) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
