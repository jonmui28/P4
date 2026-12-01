"""Lock expected-improvement choices from saved forecasts and observed values."""

import json
from pathlib import Path
import sys

import numpy as np
from scipy.special import ndtr

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
CHECKPOINTS = (10, 20)
COMBINATIONS = {
    "m15_s15": ("15", "15"),
    "m30_s15": ("30", "15"),
    "m15_s30": ("15", "30"),
    "m30_s30": ("30", "30"),
}


def expected_improvement(mean, std, incumbent):
    improvement = mean - incumbent
    z = improvement / std
    return np.maximum(improvement * ndtr(z) + std * np.exp(-0.5 * z**2) / np.sqrt(2 * np.pi), 0)


def matched_forecasts(pair, eligible):
    forecasts = {}
    for arm, row in pair.items():
        mean, std = np.asarray(row["mean"]), np.asarray(row["std"])
        if (row["eligible"] != eligible.tolist() or mean.shape != eligible.shape or std.shape != eligible.shape
                or not np.isfinite(mean).all() or not np.isfinite(std).all() or np.any(std <= 0)):
            raise ValueError("Malformed forecasts or candidate mismatch in original archives.")
        forecasts[arm] = (mean, std)
    return forecasts


def choose(pair, eligible, incumbent):
    forecasts = matched_forecasts(pair, eligible)
    choices = {}
    for key, (mean_arm, std_arm) in COMBINATIONS.items():
        mean, std = forecasts[mean_arm][0], forecasts[std_arm][1]
        choices[key] = int(eligible[np.argmax(expected_improvement(mean, std, incumbent))])
        if mean_arm == std_arm and choices[key] != pair[mean_arm]["ei_choice"]:
            raise ValueError("Original archived expected-improvement choice did not reproduce.")
    return choices


def main():
    request_path, response_path = map(Path, sys.argv[1:])
    request = json.loads(request_path.read_text())
    start = request["inputs"]["start"]
    if request["schema_version"] != 1 or type(start) is not int or not 0 <= start < 12:
        raise ValueError("Invalid original start.")
    forecasts = json.loads((INPUT / "forecasts.json").read_text())[str(start)]
    names = json.loads((INPUT / "manifest.json").read_text())["libraries"]
    libraries = []
    with np.load(INPUT / "replay.npz", allow_pickle=False) as data:
        histories, properties = data["histories"], data["y"]
        for slot, name in enumerate(names):
            checkpoints = []
            for n in CHECKPOINTS:
                observed = histories[slot, start, :n]
                eligible = np.setdiff1d(np.arange(properties.shape[1]), observed)
                incumbent = properties[slot, observed].max()
                choices = choose(forecasts[name][str(n)], eligible, incumbent)
                checkpoints.append({"checkpoint": n, "choices": choices})
            libraries.append({"library": name, "checkpoints": checkpoints})
    response = {"measurement_id": request["measurement_id"], "start_id": start, "libraries": libraries,
                "observations": {"prediction_sets": len(libraries) * len(CHECKPOINTS),
                                 "new_acquisitions": 0, "physical_measurements": 0}}
    response_path.write_text(json.dumps(response, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
