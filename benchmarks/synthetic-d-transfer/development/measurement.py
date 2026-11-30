"""Evaluate all four development libraries for one shared start."""

import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
sys.path.insert(0, str(INPUT / "worker"))

from sd_study import (ARMS, HORIZON, MODEL_SEEDS, SIMPLEX, STARTS, Library, diagnostics, statistics, trajectory)

OBSERVATIONS = ("mean_xrd_benefit", "nmf_vs_pca", "pca_vs_composition", "nmf_vs_composition",
                "scheduled_slots", "computed_slots", "oracle_swaps", "physical_measurements")


def run_library(library, start_id, initial):
    trajectories = []
    for method in ARMS:
        seeds = MODEL_SEEDS if method == "nmf" else MODEL_SEEDS[:1]
        for seed in seeds:
            rows = trajectory(library, initial, start_id, method, seed)
            labels = [seed] if method == "nmf" else list(MODEL_SEEDS)
            trajectories.append({"arm": method, "model_seeds": labels, "statistics": statistics(rows), "rows": rows})
    baseline, pca = (entry["statistics"]["auc"] for entry in trajectories[:2])
    nmf = float(np.mean([entry["statistics"]["auc"] for entry in trajectories[2:]]))
    swaps = diagnostics(library, trajectories[0]["rows"], start_id)
    return {"start_id": start_id, "initial": initial, "trajectories": trajectories, "diagnostics": swaps,
            "contrasts": {"nmf_vs_pca": pca - nmf, "pca_vs_composition": baseline - pca,
                          "nmf_vs_composition": baseline - nmf}}


def run_block(x, scans, y, starts, libraries, start_id):
    initial = starts[start_id].tolist()
    blocks = [{"library": metadata["id"], **run_library(Library(x, spectrum, values), start_id, initial)}
              for metadata, spectrum, values in zip(libraries, scans, y, strict=True)]
    observations = {name: float(np.mean([b["contrasts"][name] for b in blocks]))
                    for name in ("nmf_vs_pca", "pca_vs_composition", "nmf_vs_composition")}
    observations.update(
        mean_xrd_benefit=(observations["pca_vs_composition"] + observations["nmf_vs_composition"])/2,
        scheduled_slots=len(blocks) * len(ARMS) * len(MODEL_SEEDS) * HORIZON,
        computed_slots=sum(len(block["trajectories"]) * HORIZON for block in blocks),
        oracle_swaps=sum(len(block["diagnostics"]) for block in blocks),
        physical_measurements=0,
    )
    return {"start_id": start_id, "libraries": blocks, "observations": observations}


def main():
    request_path, response_path = map(Path, sys.argv[1:])
    request = json.loads(request_path.read_text(encoding="utf-8"))
    start_id = request["inputs"]["start"]
    if request["schema_version"] != 1 or type(start_id) is not int or start_id not in STARTS:
        raise ValueError("Invalid matched start input.")
    meta = json.loads((INPUT / "manifest.json").read_text(encoding="utf-8"))
    with np.load(INPUT / "development.npz", allow_pickle=False) as data, threadpool_limits(limits=1):
        response = run_block(data["x2"] @ SIMPLEX, data["xrd"], data["y"], data["starts"],
                             meta["libraries"], start_id)
    response_path.write_text(json.dumps({"measurement_id": request["measurement_id"], **response},
                                        allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
