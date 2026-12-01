"""Fit the exact archived PIMA core and seal its predictions for later scoring."""

import json
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np
import scipy
import torch

from measurement import CHECKPOINTS
import reference_model as historical

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"


def fit_property(x, spectra, properties, origin_indices, seed, cfg, epochs, restarts):
    recorded = {}
    builder = historical.PIMA

    def capture(*args, **kwargs):
        fitted = builder(*args, **kwargs)
        recorded["network"] = fitted
        return fitted

    observed = properties[origin_indices]
    ys = historical.standardize(observed, observed)
    with patch.object(historical, "PIMA", side_effect=capture):
        latent, trace = historical.fit_latent(x, spectra, ys, origin_indices, "pima_full", cfg, seed, epochs)
    eligible = np.setdiff1d(np.arange(len(x)), origin_indices)
    ei, mu, std, gp_log_parameters, converged = historical.gp_predict(x, latent, origin_indices, eligible, ys, seed, restarts)
    if not all(np.isfinite(v).all() for v in (ei, mu, std)):
        raise ValueError("Historical property forecasts are invalid.")
    return recorded["network"], eligible, ei, mu, std, gp_log_parameters, bool(converged), trace


def anchor_check(start, config):
    with np.load(INPUT / "legacy-array.npz", allow_pickle=False) as data:
        x, scans, y = (np.asarray(data[name], dtype=float) for name in ("x2", "x1", "y"))
    anchors, settings = config["anchors"], config["config"]
    ref = settings["reference_config"]
    indices = np.array(ref["fixed_initial_indices0"])
    archive = anchors[start]
    _, eligible, ei, mu, std, _, converged, _ = fit_property(
        x, scans, y, indices, archive["seed"], ref, settings["epochs"], settings["gp_restarts"])
    selected = int(np.argmax(ei))
    expected = int(np.searchsorted(eligible, archive["candidate"]))
    if expected >= len(eligible) or eligible[expected] != archive["candidate"]:
        raise ValueError("The recorded anchor is ineligible.")
    return {"pair": archive["pair"], "expected_candidate": archive["candidate"], "candidate": int(eligible[selected]),
            "mean_residual_std_units": float(mu[expected] - archive["mean"]),
            "std_residual_std_units": float(std[expected] - archive["std"]), "converged": converged}


def seal_prefix(x, spectra, y, history, cfg, seed, epochs, restarts):
    model, eligible, ei, mu, std, params, converged, trace = fit_property(
        x, spectra, y, history, seed, cfg, epochs, restarts)
    properties = y[history]
    scale = max(float(properties.std()), 1e-8)
    mu = mu * scale + properties.mean()
    std = std * scale
    transformed = np.maximum(spectra[history], 0)
    transformed = np.sqrt(transformed / np.maximum(transformed.max(axis=1, keepdims=True), 1e-12))
    query = historical.standardize(x[eligible], x[history])
    with torch.no_grad():
        coords = model.encode(model.e2, torch.as_tensor(query, dtype=torch.float32))[0].numpy()
    layers = [{"weights": layer.weight.detach().numpy().tolist(), "bias": layer.bias.detach().numpy().tolist()}
              for layer in model.d1 if isinstance(layer, torch.nn.Linear)]
    return {"checkpoint": len(history), "eligible": eligible.tolist(), "mean": mu.tolist(), "std": std.tolist(),
            "ei_choice": int(eligible[np.argmax(ei)]), "greedy_choice": int(eligible[np.argmax(mu)]),
            "gp_log_parameters": params, "gp_converged": converged, "fit": trace,
            "xrd_decoder": {"coords": coords.tolist(), "layers": layers, "center": transformed.mean(axis=0).tolist(),
                            "scale": np.maximum(transformed.std(axis=0), 0.05).tolist()}}


def main():
    request_path, response_path = map(Path, sys.argv[1:])
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    request = json.loads(request_path.read_text(encoding="utf-8"))
    start = request["inputs"]["start"]
    if request["schema_version"] != 1 or type(start) is not int or start not in range(12):
        raise ValueError("Invalid matched start block.")
    manifest = json.loads((INPUT / "manifest.json").read_text(encoding="utf-8"))
    config = json.loads((INPUT / "legacy-controls.json").read_text(encoding="utf-8"))
    settings = config["config"]
    anchor = anchor_check(start, config)
    libraries = []
    with np.load(INPUT / "replay.npz", allow_pickle=False) as data:
        x, spectra, y, histories = (np.asarray(data[name]) for name in ("x2", "xrd", "y", "histories"))
        for slot, name in enumerate(manifest["libraries"]):
            seed = int(np.random.SeedSequence([17292678, slot, start]).generate_state(1)[0])
            forecasts = [
                seal_prefix(x, spectra[slot], y[slot], histories[slot, start, :count], settings["reference_config"],
                            seed, settings["epochs"], settings["gp_restarts"])
                for count in CHECKPOINTS
            ]
            libraries.append({"library": name, "checkpoints": forecasts})
    result = {"measurement_id": request["measurement_id"], "start_id": start, "historical_anchor": anchor,
              "worker_environment": {"python": sys.version.split()[0], "torch": torch.__version__,
                                     "numpy": np.__version__, "scipy": scipy.__version__},
              "libraries": libraries, "observations": {"prediction_sets": len(libraries) * len(CHECKPOINTS),
                                                       "new_acquisitions": 0, "physical_measurements": 0}}
    response_path.write_text(json.dumps(result, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
