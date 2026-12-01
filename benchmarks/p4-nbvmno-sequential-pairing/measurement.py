"""Replay adaptive policy trajectories using only the observations each acquired."""

from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from scipy.spatial.distance import cdist
from threadpoolctl import threadpool_limits

from settings import ARMS, BATCH_SIZE, HORIZON, INITIAL, MODEL_SEED, START_COUNT, START_SEED


ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
sys.path.insert(0, str(INPUT / "worker"))
from sd_policy import SIMPLEX
from sd_study import trajectory
from shuffle_reference import SelectionLibrary, shuffled_trajectory


NB_FILE = "Nb_V_Mn_O_bandgap_exact300.npz"
NB_HASH = "ee15f4ae8ca27ed8ce104c7d21b3256fc839c4a2343b6618969d40d266f1ff62"


def archive():
    relative = Path(json.loads((INPUT / "archive-locator.json").read_text())["relative_home_directory"])
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("Invalid measured archive locator.")
    path = Path.home() / relative / NB_FILE
    if sha256(path.read_bytes()).hexdigest() != NB_HASH:
        raise ValueError("Measured archive checksum differs from P4 #27.")
    return np.load(path, allow_pickle=False)


def reference_starts():
    return json.loads((INPUT / "reference-starts.json").read_text())


def fresh_starts(x, controls):
    distance = cdist(x, x, "sqeuclidean")
    used = {tuple(sorted(row["initial"])) for row in controls}
    starts = []
    for start in range(START_COUNT):
        for attempt in range(256):
            rng = np.random.default_rng(np.random.SeedSequence([START_SEED, start, attempt]))
            selected = [int(rng.integers(len(x)))]
            while len(selected) < INITIAL:
                nearest = distance[selected].min(axis=0)
                nearest[selected] = -1
                ties = np.flatnonzero(np.isclose(nearest, nearest.max(), rtol=0, atol=1e-14))
                selected.append(int(rng.choice(ties)))
            signature = tuple(sorted(selected))
            if signature not in used:
                starts.append(selected)
                used.add(signature)
                break
        else:
            raise ValueError("Could not generate the frozen number of fresh maximin starting sets.")
    return starts


def preflight(library, controls):
    for block in controls:
        for arm, expected in block["choices"].items():
            old = trajectory(library, block["initial"], block["start"], arm, MODEL_SEED, horizon=INITIAL + 1)
            if old[-1]["candidate"] != expected:
                raise ValueError(f"P4 #27 parity failure for {arm}, start {block['start']}.")
    return sum(len(block["choices"]) for block in controls)


def main():
    request_path, response_path = map(Path, sys.argv[1:])
    request = json.loads(request_path.read_text())
    batch = request["inputs"]["batch"]
    if request["schema_version"] != 1 or type(batch) is not int or not 0 <= batch < START_COUNT // BATCH_SIZE:
        raise ValueError("Invalid matched replay block.")
    with archive() as data, threadpool_limits(limits=1):
        x, scans, y = data["x2"], data["x1"], data["y"]
        if x.shape != (300, 3) or scans.shape != (300, 2082) or y.shape != (300,):
            raise ValueError("Measured archive dimensions differ from P4 #27.")
        library = SelectionLibrary(x @ SIMPLEX, scans / scans.sum(axis=1, keepdims=True), y)
        controls = reference_starts()
        schedules = fresh_starts(x, controls)
        parity = preflight(library, controls) if batch == 0 else 0
        blocks = []
        for start in range(batch * BATCH_SIZE, (batch + 1) * BATCH_SIZE):
            initial = schedules[start]
            traces = {arm: trajectory(library, initial, start, arm, MODEL_SEED, horizon=HORIZON)
                      for arm in ("composition", "pca")}
            traces["shuffled_pca"] = shuffled_trajectory(library, initial, 0, start)
            blocks.append({"start": start, "initial": initial, "trajectories": traces})
    response = {"measurement_id": request["measurement_id"], "batch": batch, "blocks": blocks,
                "parity_checks": parity,
                "observations": {"completed_trajectories": len(ARMS) * len(blocks),
                                 "archived_slots": len(ARMS) * len(blocks) * HORIZON, "physical_measurements": 0}}
    response_path.write_text(json.dumps(response, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
