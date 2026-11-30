"""Run three policy trajectories from one matched start in every fresh library."""

import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from settings import ARMS, HORIZON, INITIAL, LIBRARY_COUNT, MODEL_SEED, SHUFFLE_SEED, START_COUNT

INPUT = Path(__file__).resolve().parent / "runs/input"
sys.path.insert(0, str(INPUT / "worker"))
from sd_policy import SIMPLEX, fit_decision, fit_representation
from sd_study import Library, available, fit_seed, trajectory


class SelectionLibrary(Library):
    """Keep scoring and library extrema out of the frozen selection loop."""

    def regret(self, best):
        return None


def shuffle_order(slot, start, history):
    count = len(history)
    canonical = np.argsort(history)
    positions = np.arange(count)
    rng = np.random.default_rng(np.random.SeedSequence([SHUFFLE_SEED, slot, start, count]))
    permutation = rng.permutation(count)
    while np.any(permutation == positions):
        permutation = rng.permutation(count)
    order = np.empty_like(canonical)
    order[canonical] = canonical[permutation]
    return order


def shuffled_trajectory(library, initial, slot, start):
    history = list(initial)
    rows = []
    best = -np.inf

    def record(index, prediction=None, fit=None):
        nonlocal best
        y = float(library.y[index])
        best = max(best, y)
        rows.append({"candidate": index, "property": y, "best": best, "regret": library.regret(best),
                     "prediction": prediction, "fit": fit})

    for index in history:
        record(index)
    while len(history) < HORIZON:
        measured = library.scans[history]
        representation, audit, _ = fit_representation("pca", measured, fit_seed(start, MODEL_SEED, len(history), 1))
        order = shuffle_order(slot, start, history)
        decision = fit_decision(library.x, history, library.y[history], measured[order], representation)
        eligible = available(library, history)
        mu, std, ei = decision.score(eligible, best)
        position = int(np.argmax(ei))
        selected = int(eligible[position])
        fit = {**audit, "shuffle_sources": [history[i] for i in order]}
        history.append(selected)
        record(selected, {"mean": float(mu[position]), "std": float(std[position]),
                          "ei": float(ei[position]), "gp_length": decision.properties.length}, fit)
    return rows


def run_block(data, libraries, start):
    x, scans, y, starts = (data[key] for key in ("x2", "xrd", "y", "starts"))
    if x.shape != (177, 3) or scans.shape != (LIBRARY_COUNT, 177, 281) or y.shape != (LIBRARY_COUNT, 177):
        raise ValueError("Staged library shapes differ from the frozen design.")
    if starts.shape != (LIBRARY_COUNT, START_COUNT, INITIAL) or len(libraries) != LIBRARY_COUNT:
        raise ValueError("Staged starts differ from the frozen design.")
    projected = x @ SIMPLEX
    blocks = []
    for slot, meta in enumerate(libraries):
        library = SelectionLibrary(projected, scans[slot], y[slot])
        initial = starts[slot, start].tolist()
        trajectories = {
            arm: shuffled_trajectory(library, initial, slot, start) if arm == "shuffled_pca"
            else trajectory(library, initial, start, arm, MODEL_SEED)
            for arm in ARMS
        }
        blocks.append({"library": meta["id"], "initial": initial, "trajectories": trajectories})
    observations = {"completed_trajectories": len(blocks) * len(ARMS),
                    "scheduled_slots": len(blocks) * len(ARMS) * HORIZON, "physical_measurements": 0}
    return {"start_id": start, "libraries": blocks, "observations": observations}


def main():
    request_path, response_path = map(Path, sys.argv[1:])
    request = json.loads(request_path.read_text(encoding="utf-8"))
    start = request["inputs"]["start"]
    if request["schema_version"] != 1 or type(start) is not int or start not in range(START_COUNT):
        raise ValueError("Invalid matched start input.")
    manifest = json.loads((INPUT / "manifest.json").read_text(encoding="utf-8"))
    with np.load(INPUT / "fresh-d.npz", allow_pickle=False) as data, threadpool_limits(limits=1):
        response = run_block(data, manifest["libraries"], start)
    response["measurement_id"] = request["measurement_id"]
    response_path.write_text(json.dumps(response, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
