"""Fit restored PIMA on observed rows and audit its held-out XRD-view latent forecasts."""

from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np
import torch

import reference_model as reference
from measurement import CHECKPOINTS, INPUT, fingerprint


def fit_prefix(x, measured_spectra, measured_y, history, seed, settings, archived):
    network = None
    constructor = reference.PIMA

    def capture(*args, **kwargs):
        nonlocal network
        network = constructor(*args, **kwargs)
        return network

    ys = reference.standardize(measured_y, measured_y)
    observed_only = np.zeros((len(x), measured_spectra.shape[1]), dtype=measured_spectra.dtype)
    observed_only[history] = measured_spectra
    cfg = settings["reference_config"]
    with patch.object(reference, "PIMA", side_effect=capture):
        z, _ = reference.fit_latent(x, observed_only, ys, history, "pima_full", cfg, seed, settings["epochs"])

    candidates = np.setdiff1d(np.arange(len(x)), history)
    if archived is not None:
        ei, gp_mean, gp_std, _, _ = reference.gp_predict(x, z, history, candidates, ys, seed, settings["gp_restarts"])
        if candidates.tolist() != archived["eligible"] or int(candidates[np.argmax(ei)]) != archived["ei_choice"]:
            raise ValueError(f"Mean-latent replay did not reproduce archived candidate {archived['ei_choice']}.")
        property_scale = max(float(measured_y.std()), 1e-8)
        np.testing.assert_allclose(gp_mean * property_scale + measured_y.mean(), archived["mean"], atol=1e-8, rtol=1e-6)
        np.testing.assert_allclose(gp_std * property_scale, archived["std"], atol=1e-8, rtol=1e-6)

    comp = reference.standardize(x, x[history])
    observed_sqrt = square_root_spectra(measured_spectra)
    with torch.no_grad():
        mean, log_variance = network.encode(network.e2, tensor(comp[candidates]))
        observed_latent = network.encode(network.e1, tensor(reference.standardize(observed_sqrt, observed_sqrt, 0.05)))[0]
    observed_latent = observed_latent.numpy().astype(float)
    mean, variance = mean.numpy().astype(float), log_variance.exp().numpy().astype(float)
    centers = observed_latent.mean(axis=0)
    train = comp[history]
    gram = train.T @ train + np.eye(train.shape[1])
    ridge = centers + comp[candidates] @ np.linalg.solve(gram, train.T @ (observed_latent - centers))

    encoder = sha256()
    for name, weight in network.state_dict().items():
        encoder.update(name.encode())
        encoder.update(weight.numpy().tobytes())
    forecast = {"eligible": candidates.tolist(), "mean": mean.tolist(), "variance": variance.tolist(),
                "ridge_mean": ridge.tolist(), "latent_scale": np.maximum(observed_latent.std(axis=0), 0.05).tolist(),
                "encoder_sha256": encoder.hexdigest(), "seed": seed}
    return forecast, network, observed_sqrt


def tensor(values):
    return torch.as_tensor(values, dtype=torch.float32)


def square_root_spectra(spectra):
    positive = np.maximum(spectra, 0.0)
    return np.sqrt(positive / np.maximum(positive.max(axis=1, keepdims=True), 1e-12))


def run_block(start, settings, archived, manifest_rows):
    records = []
    for group, filename, manifest in (
        ("development", "replay.npz", "manifest.json"),
        ("validation", "validation.npz", "validation-manifest.json"),
    ):
        names = json.loads((INPUT / manifest).read_bytes())["libraries"]
        if group == "validation":
            names = [lib["id"] for lib in names]
        with np.load(INPUT / filename, allow_pickle=False) as data:
            x, spectra, properties, histories = (np.asarray(data[key]) for key in ("x2", "xrd", "y", "histories"))
        for slot, name in enumerate(names):
            seed = int(np.random.SeedSequence([17292678, slot, start]).generate_state(1)[0])
            for count in CHECKPOINTS:
                history = histories[slot, start, :count]
                frozen = manifest_rows[group][name][start][str(count)]
                if history.tolist() != frozen["observed"]:
                    raise ValueError("The observed prefix does not match the pinned row manifest.")
                expected = archived[name][str(count)] if group == "development" else None
                forecast, network, observed_sqrt = fit_prefix(
                    x, spectra[slot, history], properties[slot, history], history, seed, settings, expected,
                )
                sealed = fingerprint(forecast)
                # Use the candidate spectrum only for scoring the frozen predictions.
                eligible = forecast["eligible"]
                if eligible != frozen["heldout"]:
                    raise ValueError("The candidate pool does not match the pinned row manifest.")
                target = reference.standardize(square_root_spectra(spectra[slot, eligible]), observed_sqrt, 0.05)
                with torch.no_grad():
                    xrd_latent = network.encode(network.e1, tensor(target))[0].numpy()
                records.append({"cohort": group, "library": name, "checkpoint": count, "forecast": forecast,
                                "forecast_sha256": sealed, "target": xrd_latent.tolist(), "mean_ei_parity": expected is not None})
    return records


def main():
    request_path, response_path = map(Path, sys.argv[1:])
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    request = json.loads(request_path.read_bytes())
    start = request["inputs"]["start"]
    if request["schema_version"] != 1 or type(start) is not int or not 0 <= start < 12:
        raise ValueError("Invalid matched start request.")
    archived = json.loads((INPUT / "reference-choices.json").read_bytes())[start]
    settings = json.loads((INPUT / "legacy-controls.json").read_bytes())["config"]
    manifest_rows = json.loads((INPUT / "replay-rows.json").read_bytes())
    records = run_block(start, settings, archived, manifest_rows)
    response = {"measurement_id": request["measurement_id"], "start": start, "prefixes": records,
                "worker_environment": {"python": sys.version.split()[0], "torch": torch.__version__, "numpy": np.__version__},
                "observations": {"forecast_sets": len(records), "historical_choices_reproduced": 16,
                                 "physical_measurements": 0}}
    response_path.write_text(json.dumps(response, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main()
