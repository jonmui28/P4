"""Seal held-out XRD and property predictions without reading held-out truth."""

import json
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
sys.path.insert(0, str(INPUT / "worker"))
import latent
from sd_policy import SIMPLEX, fit_decision, fit_representation
from sd_study import fit_seed

CHECKPOINTS = (10, 20, 30, 40, 59)
MODELS = ("paired", "masked", "pca")


def scales(values):
    std = values.std(axis=0)
    return values.mean(axis=0), np.where(std > 0, std, 1)


def paired_predictions(observed_x, query_x, observed_y, scans, seed):
    fitted = {}

    def capture(*args, **kwargs):
        params, losses = train(*args, **kwargs)
        fitted.update(params)
        return params, losses

    train = latent.train
    with patch.object(latent, "train", side_effect=capture):
        mean, std, _ = latent.predict(observed_x, query_x, observed_y, scans, scans.shape[1], seed)
    center, scale = scales(observed_x)
    _, coords = latent.encode((query_x - center) / scale, fitted)
    scan_center, scan_scale = scales(scans)
    basis = fitted["w_decoder"] * scan_scale
    offset = fitted["b_decoder"] * scan_scale + scan_center
    spectrum = {"coords": coords.tolist(), "basis": basis.tolist(), "offset": offset.tolist()}
    encoder = {"weights": fitted["w_spectral"].tolist(), "bias": fitted["b_spectral"].tolist(),
               "center": scan_center.tolist(), "scale": scan_scale.tolist()}
    return (mean, std), spectrum, encoder


def pca_predictions(x, history, eligible, observed_y, scans, start):
    rep, _, _ = fit_representation("pca", scans, fit_seed(start, 100, len(history), 1))
    model = fit_decision(x, history, observed_y, scans, rep)
    mean, std, _ = model.score(eligible, float(observed_y.max()))
    features = model.features
    basis = rep.basis if rep.basis is not None else np.zeros((2, scans.shape[1]))
    spectrum = {
        "coords": features.predict(model.composition[eligible]).tolist(),
        "basis": (features.scale * basis).tolist(),
        "offset": (rep.origin + features.location @ basis).tolist(),
    }
    return (mean, std), spectrum


def predict_prefix(x, history, scans, y, seed, start, control, posterior_controls):
    eligible = np.setdiff1d(np.arange(len(x)), history)
    paired, paired_xrd, xrd_encoder = paired_predictions(x[history], x[eligible], y, scans, seed)
    masked_mean, masked_std, _ = latent.predict(x[history], x[eligible], y, None, scans.shape[1], seed)
    pca, pca_xrd = pca_predictions(x, history, eligible, y, scans, start)
    predictions = (paired, (masked_mean, masked_std), pca)
    if any(mu.shape != eligible.shape or sigma.shape != eligible.shape or not np.isfinite(mu).all()
           or not np.isfinite(sigma).all() or np.any(sigma < 0) for mu, sigma in predictions):
        raise ValueError("Invalid property forecasts.")
    if [int(eligible[np.argmax(mean)]) for mean, _ in predictions] != control:
        raise ValueError("The frozen greedy reference choices did not reproduce.")
    by_model = dict(zip(MODELS, predictions, strict=True))
    if len(posterior_controls) != len(MODELS) * 2:
        raise ValueError("Preserved mean and standard deviation references are incomplete.")
    for check in posterior_controls:
        mu, sig = by_model[check["arm"].split("_", 1)[0]]
        candidate = check["candidate"]
        index = int(np.searchsorted(eligible, candidate))
        if index >= len(eligible) or eligible[index] != candidate or not np.allclose(
            [mu[index], sig[index]], [check["mean"], check["std"]], rtol=1e-12, atol=1e-12
        ):
            raise ValueError("The frozen archived GP mean or standard deviation did not reproduce.")
    return {
        "posterior_controls_verified": len(posterior_controls),
        "checkpoint": len(history), "eligible": eligible.tolist(), "greedy_parity": control,
        "property": {name: {"mean": mean.tolist(), "std": std.tolist()}
                     for name, (mean, std) in zip(MODELS, predictions, strict=True)},
        "spectrum": {"paired": paired_xrd, "pca": pca_xrd},
        "evaluator_xrd_encoder": xrd_encoder,
    }


def main():
    request_path, response_path = map(Path, sys.argv[1:])
    request = json.loads(request_path.read_text(encoding="utf-8"))
    start = request["inputs"]["start"]
    if request["schema_version"] != 1 or type(start) is not int or start not in range(12):
        raise ValueError("Invalid common-history start block.")
    manifest = json.loads((INPUT / "manifest.json").read_text(encoding="utf-8"))
    controls = json.loads((INPUT / "greedy-controls.json").read_text(encoding="utf-8"))
    reference = json.loads((INPUT / "posterior-controls.json").read_text(encoding="utf-8"))
    libraries = []
    with np.load(INPUT / "replay.npz", allow_pickle=False) as data, threadpool_limits(limits=1):
        x = data["x2"] @ SIMPLEX
        spectra, properties, histories = data["xrd"], data["y"], data["histories"]
        for slot, name in enumerate(manifest["libraries"]):
            seed = np.random.SeedSequence([17292678, slot, start])
            checkpoints = []
            for count, control, posterior in zip(CHECKPOINTS, controls[str(start)][name],
                                                 reference[str(start)][name], strict=True):
                history = histories[slot, start, :count]
                checkpoints.append(predict_prefix(x, history, spectra[slot, history], properties[slot, history],
                                                  seed, start, control, posterior))
            libraries.append({"library": name, "checkpoints": checkpoints})
    result = {"measurement_id": request["measurement_id"], "start_id": start, "libraries": libraries,
              "observations": {"prediction_sets": len(libraries) * len(CHECKPOINTS),
                               "new_acquisitions": 0, "physical_measurements": 0}}
    response_path.write_text(json.dumps(result, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
