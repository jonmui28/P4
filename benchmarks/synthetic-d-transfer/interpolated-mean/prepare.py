"""Freeze the development and opened-holdback inputs for the interpolation replay."""
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
from archive_input import source, verified_responses

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
CHECKPOINTS = [10, 19]


def pinned(path, digest):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"Approved input differs: {path.name}")
    return raw


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f"Pinned replay input differs: {path.name}")
    else:
        with path.open("xb") as handle:
            handle.write(data)


def prepare():
    descriptors = {}
    for split in ("development", "holdback"):
        root, _, _, _, approval, meta = source(split)
        relative = f"runs/input/{split}.npz"
        payload = pinned(root / relative, approval["fingerprints"][f"source:{relative}"])
        save(INPUT / f"{split}.npz", payload)
        for module in ("sd_policy.py", "sd_study.py"):
            relative = f"runs/input/worker/{module}"
            save(INPUT / "worker" / module, pinned(root / relative, approval["fingerprints"][f"source:{relative}"]))
        cases = []
        with np.load(INPUT / f"{split}.npz", allow_pickle=False) as arrays:
            starts, outcomes = arrays["starts"], arrays["y"]
        for start, response, provenance in verified_responses(split):
            indexed = []
            for i, case in enumerate(response["libraries"]):
                baseline, = [entry for entry in case["trajectories"] if entry["arm"] == "composition"]
                history = [row["candidate"] for row in baseline["rows"]]
                if (len(set(history)) != 60 or history[:10] != starts[start].tolist()
                        or not np.array_equal(outcomes[i][history], [row["property"] for row in baseline["rows"]])):
                    raise ValueError(f"Unverified history for {case['library']}, {start}.")
                diagnostics = []
                for method in ("pca", "nmf"):
                    for size in CHECKPOINTS:
                        found, = [q for q in case["diagnostics"] if q["method"] == method
                                  and q["checkpoint"] == size and q["model_seed"] == 100]
                        diagnostics.append({"method": method, "checkpoint": size,
                                            "history":history[:size], "eligible":found["eligible"],
                                            "predicted":{key:found["predicted"][key] for key in ("candidate","mean","std","ei")}})
                indexed.append({"library": case["library"],"index":i,"records":diagnostics})
            cases.append({"start":start,"libraries":indexed,"provenance":provenance})
        descriptors[split] = {"cases":cases, "ids":[lib["id"] for lib in meta["libraries"]]}
    payload = json.dumps(descriptors,allow_nan=False,separators=(",",":")).encode("utf-8")
    save(INPUT/"histories.json.gz",gzip.compress(payload,mtime=0))
    print("Verified 192 common early histories, with one archived seed per representation.")


if __name__=="__main__":
    prepare()
