"""Choose greedily and by EI from each model's same fitted posterior."""

import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from acquisition import expected_improvement, select

INPUT = Path(__file__).resolve().parent / "runs/input"
sys.path.insert(0, str(INPUT / "worker"))
from latent import predict
from sd_policy import SIMPLEX, fit_decision, fit_representation
from sd_study import fit_seed

CHECKPOINTS = (10, 20, 30, 40, 59)
MODELS = ("paired", "masked", "pca")
ARMS = tuple(f"{model}_{rule}" for model in MODELS for rule in ("greedy", "ei"))


def replay_history(x, scans, y, archived, expected, slot, start):
    rows = []
    for count, control in zip(CHECKPOINTS, expected, strict=True):
        history = archived[:count]
        eligible = np.setdiff1d(np.arange(len(x)), history)
        observed_y = y[history]
        observed_scans = scans[history]
        incumbent = float(observed_y.max())
        seed = np.random.SeedSequence([17292678, slot, start])
        paired_mean, paired_std, _ = predict(x[history], x[eligible], observed_y, observed_scans,
                                            scans.shape[1], seed)
        masked_mean, masked_std, _ = predict(x[history], x[eligible], observed_y, None, scans.shape[1], seed)
        pca, _, _ = fit_representation("pca", observed_scans, fit_seed(start, 100, count, 1))
        pca_mean, pca_std, _ = fit_decision(x, history, observed_y, observed_scans, pca).score(eligible, incumbent)
        posteriors = ((paired_mean, paired_std), (masked_mean, masked_std), (pca_mean, pca_std))
        choices = {}
        selected_predictions = {}
        for name, (mean, std) in zip(MODELS, posteriors, strict=True):
            ei = expected_improvement(mean, std, incumbent)
            for rule, scores in (("greedy", mean), ("ei", ei)):
                arm = f"{name}_{rule}"
                candidate = select(eligible, scores)
                choices[arm] = candidate
                index = int(np.searchsorted(eligible, candidate))
                selected_predictions[arm] = {"mean": float(mean[index]), "std": float(std[index]),
                                             "expected_improvement": float(ei[index])}
        if [choices[f"{model}_greedy"] for model in MODELS] != control:
            raise ValueError(f"Greedy parity failed at library {slot}, start {start}, prefix {count}.")
        rows.append({"checkpoint": count, "choices": choices, "incumbent": incumbent,
                     "predictions": selected_predictions})
    return rows


def main():
    request_path, response_path = map(Path, sys.argv[1:])
    request = json.loads(request_path.read_text(encoding="utf-8"))
    start = request["inputs"]["start"]
    if request["schema_version"] != 1 or type(start) is not int or start not in range(12):
        raise ValueError("Invalid common-history start block.")
    manifest = json.loads((INPUT / "manifest.json").read_text(encoding="utf-8"))
    expected = json.loads((INPUT / "greedy-controls.json").read_text(encoding="utf-8"))
    with np.load(INPUT / "replay.npz", allow_pickle=False) as data, threadpool_limits(limits=1):
        x = data["x2"] @ SIMPLEX
        spectra, y, histories = data["xrd"], data["y"], data["histories"]
        libraries = [
            {"library": name, "checkpoints": replay_history(x, spectra[slot], y[slot], histories[slot, start],
                                                          expected[str(start)][name], slot, start)}
            for slot, name in enumerate(manifest["libraries"])
        ]
    response = {"measurement_id": request["measurement_id"], "start_id": start, "libraries": libraries,
                "observations": {"replay_decisions": len(libraries) * len(CHECKPOINTS) * len(ARMS),
                                 "new_acquisitions": 0, "physical_measurements": 0}}
    response_path.write_text(json.dumps(response, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
