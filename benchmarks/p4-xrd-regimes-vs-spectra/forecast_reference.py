"""Seal observed-only spectra forecasts and acquisition decisions."""

from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from scipy.linalg import solve_triangular
from scipy.spatial.distance import cdist
from threadpoolctl import threadpool_limits


ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
sys.path.insert(0, str(INPUT / "worker"))
from ei_reference import reference_ei
from sd_policy import PropertyModel, SIMPLEX, matern


NB_FILE = "Nb_V_Mn_O_bandgap_exact300.npz"
NB_HASH = "ee15f4ae8ca27ed8ce104c7d21b3256fc839c4a2343b6618969d40d266f1ff62"
LENGTHS = (None, 4.0, 2.0, 1.0, 0.5, 0.25, 0.125)


def archive():
    relative = Path(json.loads((INPUT / "archive-locator.json").read_text())["relative_home_directory"])
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("Invalid measured archive locator.")
    path = Path.home() / relative / NB_FILE
    if sha256(path.read_bytes()).hexdigest() != NB_HASH:
        raise ValueError("Measured archive checksum differs from P4 #34.")
    return np.load(path, allow_pickle=False)


def features(scans):
    return np.sqrt(scans / scans.sum(axis=1, keepdims=True))


def weights(squared_distances, length, loo=False):
    logits = np.zeros_like(squared_distances) if length is None else -0.5 * squared_distances / length**2
    if loo:
        np.fill_diagonal(logits, -np.inf)
    similarities = np.exp(logits - logits.max(axis=1, keepdims=True))
    return similarities / similarities.sum(axis=1, keepdims=True)


def predict_spectra(mixture, observed):
    predicted = mixture @ observed
    return predicted / np.linalg.norm(predicted, axis=1, keepdims=True)


def context(block, x):
    saved = block["sealed"]
    eligible = np.setdiff1d(np.arange(len(x)), block["history"])
    query = (x[eligible] - np.asarray(saved["center"])) / saved["scale"]
    base = PropertyModel(**{key: np.asarray(value) if isinstance(value, list) else value
                           for key, value in saved["base"].items()})
    return eligible, query, base, saved["additive"]["spectral"], saved["incumbent"]


def spectral_acquisition(query, base, fit, incumbent, observed_spectrum, query_spectrum):
    if fit["weight"] == 0:
        return base.acquisition(query, incumbent), None
    composition = matern(cdist(query, base.training), base.length)
    similarity = matern(cdist(query_spectrum, observed_spectrum) / fit["scale"], fit["spectral_length"])
    cross = composition * (1 - fit["weight"]) + similarity * fit["weight"]
    mean = base.location + base.scale * (cross @ np.asarray(fit["coefficients"]))
    solved = solve_triangular(np.asarray(fit["factor"]), cross.T, lower=True)
    std = base.scale * np.sqrt(np.maximum(1 - np.sum(solved**2, axis=0), 0))
    return (mean, std, reference_ei({"mean": mean, "std": std}, incumbent)), similarity


def forecast(block, x, observed):
    eligible, query, base, fit, incumbent = context(block, x)
    distances = cdist(base.training, base.training, "sqeuclidean")
    loss = []
    for length in LENGTHS:
        held_out = predict_spectra(weights(distances, length, loo=True), observed)
        loss.append(float(np.mean(np.sum((held_out - observed)**2, axis=1) / 2)))
    selected = min(range(len(loss)), key=lambda index: loss[index])
    mixture = weights(cdist(query, base.training, "sqeuclidean"), LENGTHS[selected])
    predicted = predict_spectra(mixture, observed)
    (mean, std, ei), _ = spectral_acquisition(query, base, fit, incumbent, observed, predicted)
    return {"start": block["start"], "history": block["history"], "eligible": eligible, "length": LENGTHS[selected],
            "loo_loss": loss, "mixture": mixture, "mean": mean, "std": std, "ei": ei,
            "choice": int(eligible[np.argmax(ei)])}


def main():
    request_path, response_path = map(Path, sys.argv[1:])
    request = json.loads(request_path.read_text())
    if request["schema_version"] != 1 or request["inputs"] != {"batch": 0}:
        raise ValueError("Invalid frozen replay request.")
    sealed = json.loads((INPUT / "sealed-fits.json").read_text())
    with archive() as data, threadpool_limits(limits=1):
        x, scans = data["x2"] @ SIMPLEX, data["x1"]
        results = [forecast(block, x, features(scans[block["history"]])) for block in sealed]
    response = {"measurement_id": request["measurement_id"], "prefixes": results,
                "observations": {"prefixes": len(results), "physical_measurements": 0, "new_acquisitions": 0}}
    response_path.write_text(json.dumps(response, allow_nan=False, default=np.ndarray.tolist) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
