"""Restore raw composition geometry while holding overall GP input scale constant."""

import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np
from scipy.spatial.distance import pdist
from threadpoolctl import threadpool_limits

import latent
from latent import gp_predict, standardize

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
sys.path.insert(0, str(INPUT / "worker"))
from sd_policy import SIMPLEX, fit_decision, rms

CHECKPOINTS = (10, 20, 30, 40, 59)
KINDS = ("paired", "masked")
ARMS = ("archived_composition", "raw_fixed_gp",
        *(f"{kind}_{view}" for kind in KINDS for view in ("original", "scaled", "combined")))
LATENT_MODEL_SEED = 17292678


def match_geometry(raw_fit, raw_query, latent_fit, latent_query):
    raw_rms = rms(pdist(raw_fit))
    latent_rms = rms(pdist(latent_fit))
    if raw_rms <= 0:
        raise ValueError("Invalid zero-variation raw composition.")
    if latent_rms == 0:
        return None
    factor = raw_rms / latent_rms
    fit_scaled, query_scaled = factor * latent_fit, factor * latent_query
    mix_fit = np.column_stack((raw_fit, fit_scaled)) / np.sqrt(2)
    mix_query = np.column_stack((raw_query, query_scaled)) / np.sqrt(2)
    return fit_scaled, query_scaled, mix_fit, mix_query, factor


def reproduce_encoder(x, query, observed, scans, spectrum_size, seed):
    recovered = {}

    def record(fit, query_z, target):
        recovered.update(fit=fit.copy(), query=query_z.copy())
        return gp_predict(fit, query_z, target)

    # Capture the exact coordinates actually passed by the approved predictor.
    with patch.object(latent, "gp_predict", side_effect=record):
        mean, _, _ = latent.predict(x, query, observed, scans, spectrum_size, seed)
    fit, query_z = recovered["fit"], recovered["query"]
    fingerprint = hashlib.sha256(fit.tobytes() + query_z.tobytes()).hexdigest()
    return fit, query_z, mean, fingerprint


def replay_history(x, scans, y, archived, expected, slot, start):
    rows = []
    for index, count in enumerate(CHECKPOINTS):
        history = archived[:count]
        eligible = np.setdiff1d(np.arange(len(x)), history)
        observed = y[history]
        y_fit = standardize(observed[:, None])
        baseline = fit_decision(x, history, observed)
        raw_fit, raw_query = baseline.composition[history], baseline.composition[eligible]
        choices = {}

        def choose(name, mean):
            if mean.shape != eligible.shape or not np.isfinite(mean).all():
                raise ValueError(f"Invalid candidate scores for {name}.")
            choices[name] = int(eligible[np.argmax(mean)])

        choose("archived_composition", baseline.score(eligible, float(observed.max()))[0])
        choose("raw_fixed_gp", gp_predict(raw_fit, raw_query, y_fit)[0])
        seed = np.random.SeedSequence([LATENT_MODEL_SEED, slot, start])
        factors, coordinate_hashes = {}, {}
        for kind, measured in (("paired", scans[history]), ("masked", None)):
            z, z_query, mean, coordinate_hashes[kind] = reproduce_encoder(
                x[history], x[eligible], observed, measured, scans.shape[1], seed)
            choose(f"{kind}_original", mean)
            geometry = match_geometry(raw_fit, raw_query, z, z_query)
            if geometry is None:
                factors[kind] = None
                choices[f"{kind}_scaled"] = None
                choices[f"{kind}_combined"] = None
                continue
            fit_scaled, query_scaled, mix_fit, mix_query, factor = geometry
            factors[kind] = factor
            choose(f"{kind}_scaled", gp_predict(fit_scaled, query_scaled, y_fit)[0])
            choose(f"{kind}_combined", gp_predict(mix_fit, mix_query, y_fit)[0])
        if [choices[k] for k in ("paired_original", "masked_original", "archived_composition")] != expected[index]:
            raise ValueError(f"Archived reference parity failed at library {slot}, start {start}, checkpoint {count}.")
        rows.append({"checkpoint": count, "choices": choices, "distance_scale_factors": factors,
                     "original_coordinate_sha256": coordinate_hashes})
    return rows


def main():
    request_path, response_path = map(Path, sys.argv[1:])
    request = json.loads(request_path.read_text(encoding="utf-8"))
    start = request["inputs"]["start"]
    if request["schema_version"] != 1 or type(start) is not int or start not in range(12):
        raise ValueError("Invalid common-history start block.")
    manifest = json.loads((INPUT / "manifest.json").read_text(encoding="utf-8"))
    controls = json.loads((INPUT / "archive-controls.json").read_text(encoding="utf-8"))
    with np.load(INPUT / "replay.npz", allow_pickle=False) as data, threadpool_limits(limits=1):
        x = data["x2"] @ SIMPLEX
        spectra, y, histories = data["xrd"], data["y"], data["histories"]
        libraries = [
            {"library": name, "checkpoints": replay_history(x, spectra[slot], y[slot], histories[slot, start],
                                                          controls["start_choices"][str(start)][name], slot, start)}
            for slot, name in enumerate(manifest["libraries"])
        ]
    replay = sum(index is not None for library in libraries for row in library["checkpoints"] for index in row["choices"].values())
    response = {"measurement_id": request["measurement_id"], "start_id": start, "libraries": libraries,
                "observations": {"replay_decisions": replay, "new_acquisitions": 0, "physical_measurements": 0}}
    response_path.write_text(json.dumps(response, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
