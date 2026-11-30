"""Compare the frozen composition-latent GP and trained property head at each prefix."""

import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from latent import encode, gp_predict, standardize, train

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
sys.path.insert(0, str(INPUT / "worker"))
from sd_policy import SIMPLEX

CHECKPOINTS = (10, 20, 30, 40, 59)
ARMS = ("paired_gp", "paired_head", "masked_gp", "masked_head")
LATENT_MODEL_SEED = 17292678


def compare_heads(x, query_x, y, scans, spectrum_size, seed):
    center = x.mean(axis=0)
    scale = x.std(axis=0)
    scale = np.where(scale > 0, scale, 1)
    x_fit = (x - center) / scale
    x_query = (query_x - center) / scale
    y_standard = standardize(y[:, None])
    scan_standard = standardize(scans) if scans is not None else None
    params, losses = train(x_fit, y_standard, scan_standard, spectrum_size, seed)
    _, z_fit = encode(x_fit, params)
    _, z_query = encode(x_query, params)
    z_center, z_scale = z_fit.mean(axis=0), z_fit.std(axis=0)
    z_scale = np.where(z_scale > 0, z_scale, 1)
    mean, _ = gp_predict((z_fit - z_center) / z_scale, (z_query - z_center) / z_scale, y_standard)
    gp = float(y.mean()) + (float(y.std()) or 1.0) * mean
    head = (z_query @ params["w_property"] + params["b_property"]).ravel()
    return gp, head, losses


def replay_history(x, scans, y, archived, expected, slot, start):
    rows = []
    for index, count in enumerate(CHECKPOINTS):
        history = archived[:count]
        eligible = np.setdiff1d(np.arange(len(x)), history)
        observations = y[history]
        seed = np.random.SeedSequence([LATENT_MODEL_SEED, slot, start])
        choices, losses = {}, {}
        for kind, measured in (("paired", scans[history]), ("masked", None)):
            gp, head, losses[kind] = compare_heads(x[history], x[eligible], observations, measured, scans.shape[1], seed)
            if not np.isfinite(gp).all() or not np.isfinite(head).all():
                raise ValueError("A head returned invalid predictions.")
            choices[f"{kind}_gp"] = int(eligible[np.argmax(gp)])
            choices[f"{kind}_head"] = int(eligible[np.argmax(head)])
        if [choices["paired_gp"], choices["masked_gp"]] != expected[index]:
            raise ValueError(f"Archived GP parity failed at library {slot}, start {start}, checkpoint {count}.")
        rows.append({"checkpoint": count, "choices": choices, "losses": losses})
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
    response = {"measurement_id": request["measurement_id"], "start_id": start, "libraries": libraries,
                "observations": {"replay_decisions": len(libraries) * len(CHECKPOINTS) * len(ARMS),
                                 "new_acquisitions": 0, "physical_measurements": 0}}
    response_path.write_text(json.dumps(response, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
