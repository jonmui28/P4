"""Load checksum-pinned row-paired measurements from the existing Locust archive."""

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.spatial.distance import cdist

from settings import DATASETS, INITIAL, START_COUNT

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"


def load_datasets():
    relative = Path(json.loads((INPUT/"archive-locator.json").read_text())["relative_home_directory"])
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("Invalid archive locator.")
    folder = Path.home() / relative
    datasets = {}
    for name, (filename, expected, y_key, n, channels, seed, units) in DATASETS.items():
        path = folder / filename
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Paired experimental archive differs for {name}.")
        with np.load(path, allow_pickle=False) as data:
            x, scans, q, y = (data[key] for key in ("x2","x1","q",y_key))
            if str(data["objective"].item()) != "maximize":
                raise ValueError("Objective direction differs from the archived task.")
            ids = data["sample_no"] if "sample_no" in data else np.arange(n)
        if (x.shape != (n,3) or scans.shape != (n,channels) or q.shape != (channels,) or y.shape != (n,)
                or not all(np.isfinite(values).all() for values in (x,scans,q,y))
                or np.any(x<0) or np.any(scans<0) or np.any(np.diff(q)<=0) or not np.allclose(x.sum(1),1)
                or len(np.unique(x,axis=0)) != n or ids.shape != (n,) or len(np.unique(ids)) != n
                or np.ptp(y)<=0 or np.any(scans.sum(1)<=0)):
            raise ValueError(f"Incomplete or malformed aligned measurements for {name}.")
        norm = scans/scans.sum(1,keepdims=True)
        datasets[name] = (x, norm, q, y)
    one, two = datasets["feco_kerr"], datasets["feco_coercivity"]
    if not all(np.array_equal(a,b) for a,b in zip(one[:3],two[:3],strict=True)):
        raise ValueError("The FeCoNi objectives do not share the same composition and XRD rows.")
    return datasets


def starts_from_grid(x, seed):
    distance = cdist(x,x,"sqeuclidean")
    starts = []
    for start in range(START_COUNT):
        for attempt in range(32):
            rng = np.random.default_rng(np.random.SeedSequence([seed,start,attempt]))
            selected = [int(rng.integers(len(x)))]
            while len(selected)<INITIAL:
                nearest = distance[selected].min(axis=0)
                nearest[selected] = -1
                ties = np.flatnonzero(np.isclose(nearest,nearest.max(),rtol=0,atol=1e-14))
                selected.append(int(rng.choice(ties)))
            if selected not in starts:
                starts.append(selected)
                break
        else:
            raise ValueError("Could not build all distinct ordered starts.")
    return starts
