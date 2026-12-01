"""Read the original candidate arrays without materializing measured XRD in the repository."""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
NB_NAME = "nbvmno_gap"
NB_FILE = "Nb_V_Mn_O_bandgap_exact300.npz"
NB_HASH = "ee15f4ae8ca27ed8ce104c7d21b3256fc839c4a2343b6618969d40d266f1ff62"
CHECKPOINTS = (10, 20)
START_COUNT = 24


@dataclass
class Library:
    x: np.ndarray
    spectra: np.ndarray
    y: np.ndarray
    scan_axis: np.ndarray


def load_libraries():
    meta = json.loads((INPUT/"synthetic-manifest.json").read_text())
    with np.load(INPUT/"synthetic.npz", allow_pickle=False) as data:
        x, scans, y, q = (data[key] for key in ("x2", "xrd", "y", "q"))
    seeds = {row["id"]: row for row in meta["libraries"]}
    libraries = {name:Library(x, scans[slot], y[slot], q) for slot,name in enumerate(seeds)}
    relative = Path(json.loads((INPUT/"archive-locator.json").read_text())["relative_home_directory"])
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("Invalid archive locator.")
    path = Path.home() / relative / NB_FILE
    if hashlib.sha256(path.read_bytes()).hexdigest() != NB_HASH:
        raise ValueError("Nb-V-Mn-O benchmark checksum differs.")
    with np.load(path,allow_pickle=False) as data:
        x, scans, y, q = (data[key] for key in ("x2", "x1", "y", "q"))
    libraries[NB_NAME] = Library(x, scans / scans.sum(axis=1,keepdims=True), y, q)
    return libraries,seeds,json.loads((INPUT/"histories.json").read_text())
