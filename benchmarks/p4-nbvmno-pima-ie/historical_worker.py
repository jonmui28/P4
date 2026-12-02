"""Run a matched XRD-pairing by acquisition-rule replay on NbVMnO."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
import torch

from measurement import INPUT

sys.path.insert(0, str(INPUT))
from pima_policy import fit_history, integrated_scores


INITIAL = 10
TOTAL = 20
ARMS = ("intact_mean", "intact_integrated", "shuffled_mean", "shuffled_integrated")
ARCHIVE_SHA = "ee15f4ae8ca27ed8ce104c7d21b3256fc839c4a2343b6618969d40d266f1ff62"


def folder_json(name):
    return json.loads((INPUT / name).read_bytes())


def archive():
    relative = Path(folder_json("archive-locator.json")["relative_home_directory"])
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("Invalid NbVMnO archive location.")
    path = Path.home() / relative / "Nb_V_Mn_O_bandgap_exact300.npz"
    if sha256(path.read_bytes()).hexdigest() != ARCHIVE_SHA:
        raise ValueError("The measured archive does not match #27 and #32.")
    with np.load(path, allow_pickle=False) as data:
        x, scans, y = (np.asarray(data[name]) for name in ("x2", "x1", "y"))
    if (x.shape, scans.shape, y.shape) != ((300, 3), (300, 2082), (300,)):
        raise ValueError("Unexpected measured archive dimensions.")
    if not all(np.isfinite(array).all() for array in (x, scans, y)) or np.ptp(y) <= 0:
        raise ValueError("The archive is invalid.")
    return x, scans, y


def shuffle_source(history, start):
    seed = np.random.SeedSequence([69109161, start, *history.tolist()])
    rng = np.random.default_rng(seed)
    native = np.arange(len(history))
    for _ in range(128):
        permutation = rng.permutation(len(history))
        if np.all(permutation != native):
            return history[permutation]
    raise ValueError("No valid measured-only derangement.")


def select(x, scans, y, start, settings, calibration):
    start_id = start["start"]
    x2_reference = start["ids"]
    np.testing.assert_array_equal(y[x2_reference], start["y"])
    initial = np.asarray(start["initial"])
    if initial.tolist() != x2_reference[:INITIAL] or len(set(x2_reference)) != TOTAL:
        raise ValueError("Invalid matched x2-only reference.")
    histories = {arm: initial.copy() for arm in ARMS}
    seed = int(np.random.SeedSequence([21714112, start_id]).generate_state(1)[0])
    diagnostics = []
    shuffles = []
    for _ in range(INITIAL, TOTAL):
        fits, choices = {}, {}
        for arm in ARMS:
            history = histories[arm]
            pairing, rule = arm.split("_")
            key = (pairing, tuple(history))
            source = history if pairing == "intact" else shuffle_source(history, start_id)
            if pairing == "shuffled":
                shuffles.append({"arm": arm, "measurement": len(history) + 1, "sources": source.tolist()})
            if key not in fits:
                scans_used = np.zeros_like(scans)
                scans_used[history] = scans[source]
                fits[key] = fit_history(x, scans_used, y, history, seed, settings)
            fitted = fits[key]
            mean_ei = fitted[0][0]
            eligible = fitted[3]
            local_mean_choice = int(eligible[np.argmax(mean_ei)])
            if rule == "mean":
                choices[arm] = local_mean_choice
                continue
            scores, check, multiplier, order = integrated_scores(x, history, fitted, calibration)
            if not np.isfinite(scores).all() or not np.isfinite(check).all():
                raise ValueError("Nonfinite integrated acquisition score.")
            top, alternate = int(np.argmax(scores)), int(np.argmax(check))
            chosen = int(eligible[top])
            choices[arm] = chosen
            diagnostics.append({"arm": arm, "measurement": len(history) + 1, "candidate": chosen,
                                "local_mean_choice": local_mean_choice, "check_choice": int(eligible[alternate]), "order": order,
                                "score_gap": float(scores[top] - scores[alternate]), "variance_multiplier": multiplier})
        for arm in ARMS:
            histories[arm] = np.append(histories[arm], choices[arm])
    histories["x2_only"] = np.asarray(x2_reference)
    paths = {}
    for arm, ids in histories.items():
        if len(set(ids)) != TOTAL:
            raise ValueError("Repeated selection in a policy history.")
        error = 100 * (y.max() - np.maximum.accumulate(y[ids])[INITIAL - 1:]) / np.ptp(y)
        paths[arm] = {"ids": ids.tolist(), "regret_pp": error.tolist()}
    return {"start": start_id, "paths": paths, "quadrature": diagnostics, "shuffles": shuffles, "zero_width_parity": 2}


def main():
    request_path, response_path = map(Path, sys.argv[1:])
    request = json.loads(request_path.read_bytes())
    block = request["inputs"]["block"]
    if request["schema_version"] != 1 or type(block) is not int or not 0 <= block < 12:
        raise ValueError("Invalid matched replay block.")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    x, scans, y = archive()
    settings = deepcopy(folder_json("legacy-controls.json")["config"])
    settings["reference_config"]["xrd_dim"] = scans.shape[1]
    settings["reference_config"]["xrd_encoder"][0] = scans.shape[1]
    calibration = folder_json("calibration.json")
    baseline = folder_json("baseline.json")["starts"]
    trajectories = [select(x, scans, y, start, settings, calibration) for start in baseline[2 * block:2 * block + 2]]
    response = {"measurement_id": request["measurement_id"], "block": block, "trajectories": trajectories,
                "observations": {"trajectories": 10, "retrospective_slots": 200, "physical_measurements": 0}}
    response_path.write_text(json.dumps(response, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main()
