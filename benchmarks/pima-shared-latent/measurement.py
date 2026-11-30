"""Replay fixed composition-only histories with two latent and two frozen surrogate fits."""

import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from latent import predict

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
sys.path.insert(0, str(INPUT / "worker"))
from sd_policy import SIMPLEX, fit_decision, fit_representation
from sd_study import fit_seed

CHECKPOINTS = (10, 20, 30, 40, 59)
ARMS = ("paired_latent", "masked_latent", "composition", "pca")
MODEL_SEED = 100
LATENT_MODEL_SEED = 17292678


def baseline_mean(composition, history, eligible, y, scans, start):
    incumbent = float(y.max())
    reference = fit_decision(composition, history, y)
    rep, _, _ = fit_representation("pca", scans, fit_seed(start, MODEL_SEED, len(history), 1))
    with_pca = fit_decision(composition, history, y, scans, rep)
    return reference.score(eligible, incumbent)[0], with_pca.score(eligible, incumbent)[0]


def replay_history(x, scans, y, archived, slot, start):
    rows = []
    for count in CHECKPOINTS:
        history = archived[:count]
        eligible = np.setdiff1d(np.arange(len(x)), history)
        observations = y[history]
        measured = scans[history]
        seed = np.random.SeedSequence([LATENT_MODEL_SEED, slot, start])
        paired, _, pair_loss = predict(x[history], x[eligible], observations, measured, scans.shape[1], seed)
        masked, _, mask_loss = predict(x[history], x[eligible], observations, None, scans.shape[1], seed)
        composition, pca = baseline_mean(x, history, eligible, observations, measured, start)
        means = (paired, masked, composition, pca)
        if any(values.shape != eligible.shape or not np.isfinite(values).all() for values in means):
            raise ValueError("A surrogate returned invalid predictive means.")
        choices = {arm: int(eligible[np.argmax(values)]) for arm, values in zip(ARMS, means, strict=True)}
        rows.append({"checkpoint": count, "choices": choices, "paired_loss": pair_loss, "masked_loss": mask_loss})
    return rows


def main():
    request_path, response_path = map(Path, sys.argv[1:])
    request = json.loads(request_path.read_text(encoding="utf-8"))
    start = request["inputs"]["start"]
    if request["schema_version"] != 1 or type(start) is not int or start not in range(12):
        raise ValueError("Invalid common-history start block.")
    manifest = json.loads((INPUT / "manifest.json").read_text(encoding="utf-8"))
    with np.load(INPUT / "replay.npz", allow_pickle=False) as data, threadpool_limits(limits=1):
        x = data["x2"] @ SIMPLEX
        spectra, y, histories = data["xrd"], data["y"], data["histories"]
        libraries = [
            {"library": name, "checkpoints": replay_history(x, spectra[slot], y[slot], histories[slot, start], slot, start)}
            for slot, name in enumerate(manifest["libraries"])
        ]
    response = {"measurement_id": request["measurement_id"], "start_id": start, "libraries": libraries,
                "observations": {"replay_decisions": len(libraries) * len(CHECKPOINTS) * len(ARMS),
                                 "new_acquisitions": 0, "physical_measurements": 0}}
    response_path.write_text(json.dumps(response, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
