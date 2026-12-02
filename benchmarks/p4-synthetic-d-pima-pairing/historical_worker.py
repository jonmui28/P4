"""Complete the two shuffled PIMA paths while reusing the sealed controls."""

import json
from pathlib import Path
import sys

import numpy as np
import torch

from measurement import INPUT

sys.path.insert(0, str(INPUT))
from pairing_policy import shuffle_source
from pima_policy import fit_history, integrated_scores, read_json


ARMS = ("shuffled_mean", "shuffled_integrated")
INITIAL = 10
TOTAL = 20


def complete(x, scans, values, archived, seed, start, settings, calibration):
    paths = archived["paths"].copy()
    histories = {arm: np.asarray(paths["x2_only"][:INITIAL]) for arm in ARMS}
    shuffles, diagnostics = [], []
    for _ in range(INITIAL, TOTAL):
        fits, choices = {}, {}
        for arm in ARMS:
            history = histories[arm]
            source = shuffle_source(history, start)
            shuffles.append({"arm": arm, "measurement": len(history) + 1, "sources": source.tolist()})
            key = tuple(history)
            if key not in fits:
                assigned = np.zeros_like(scans)
                assigned[history] = scans[source]
                fits[key] = fit_history(x, assigned, values, history, seed, settings)
            fitted = fits[key]
            eligible = fitted[3]
            mean_choice = int(eligible[np.argmax(fitted[0][0])])
            if arm == "shuffled_mean":
                choices[arm] = mean_choice
                continue
            scores, check, _multiplier, order = integrated_scores(x, history, fitted, calibration)
            if not np.all(np.isfinite(scores)) or not np.all(np.isfinite(check)):
                raise ValueError("The integrated EI calculation returned nonfinite scores.")
            best, alternate = int(np.argmax(scores)), int(np.argmax(check))
            choices[arm] = int(eligible[best])
            diagnostics.append({"arm": arm, "measurement": len(history) + 1, "candidate": choices[arm],
                                "local_mean_choice": mean_choice, "check_choice": int(eligible[alternate]),
                                "primary_order": order, "check_order": 41 if order == 61 else 15,
                                "score_gap": float(scores[best] - scores[alternate])})
        for arm in ARMS:
            histories[arm] = np.append(histories[arm], choices[arm])
    paths.update({arm: ids.tolist() for arm, ids in histories.items()})
    results = {}
    for arm, ids in paths.items():
        regret = 100 * (values.max() - np.maximum.accumulate(values[ids])[INITIAL - 1:]) / np.ptp(values)
        results[arm] = {"ids": ids, "regret_pp": regret.tolist()}
    return {"paths": results, "shuffles": shuffles, "quadrature": diagnostics, "zero_width_parity": 1}


def main():
    request_path, response_path = map(Path, sys.argv[1:])
    request = json.loads(request_path.read_bytes())
    start = request["inputs"]["start"]
    if request["schema_version"] != 1 or type(start) is not int or not 0 <= start < 8:
        raise ValueError("Invalid Synthetic D block.")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    settings = read_json("legacy-controls.json")["config"]
    calibration = read_json("calibration.json")
    libraries = read_json("validation-manifest.json")["libraries"]
    archived = read_json("archived-controls.json")[start]
    frozen = read_json("replay-rows.json")["validation"]
    trajectories = []
    with np.load(INPUT / "validation.npz", allow_pickle=False) as data:
        x, scans, values = (data[name] for name in ("x2", "xrd", "y"))
    for slot, library in enumerate(libraries):
        name = library["id"]
        if archived[name]["paths"]["x2_only"][:10] != frozen[name][start]["10"]["observed"]:
            raise ValueError("The shared starting points do not match the pin.")
        if np.ptp(values[slot]) <= 0:
            raise ValueError(f"The property range is zero for {name}.")
        seed = int(np.random.SeedSequence([17292678, slot, start]).generate_state(1)[0])
        result = complete(x, scans[slot], values[slot], archived[name], seed, start, settings, calibration)
        trajectories.append({"library": name, **result})
    response = {"measurement_id": request["measurement_id"], "start": start, "trajectories": trajectories,
                "observations": {"new_shuffled_trajectories": 16, "new_simulated_choices": 160, "physical_measurements": 0}}
    response_path.write_text(json.dumps(response, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main()
