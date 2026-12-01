"""Generate and seal fresh Synthetic D libraries on the Locust worker."""

import hashlib
import json
from pathlib import Path
import sys

import numpy as np

from settings import INITIAL, LIBRARY_COUNT, SEED_DOMAIN, START_COUNT, START_SEED

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
OUTPUT = ROOT / "runs/fixture"
sys.path.insert(0, str(INPUT / "worker"))
from development.prepare import starts_from_grid
from generate import LIBRARY_SHA256, array_archive, fingerprints, load_reference, write_bytes
from transfer_models import phase_map, property_values


def seed(slot, attempt, purpose):
    key = f"{SEED_DOMAIN}/{slot}/{attempt}/{purpose}"
    return int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "little")


def qualify(fractions, scans, y):
    if not all(np.isfinite(array).all() for array in (fractions, scans, y)):
        return "nonfinite"
    if (np.any(fractions < 0) or np.any(scans < 0)
            or not np.allclose(fractions.sum(axis=1), 1, atol=1e-10, rtol=0)
            or not np.allclose(scans.sum(axis=1), 1, atol=1e-10, rtol=0)):
        return "invalid_normalization"
    if np.ptp(y) <= 0:
        return "undefined_regret_scale"
    return None


def matched_starts(x, slot):
    for attempt in range(32):
        design_seed = START_SEED + slot + attempt * LIBRARY_COUNT
        try:
            return starts_from_grid(x, design_seed), design_seed, attempt
        except ValueError as error:
            if str(error) != "The frozen schedule needs 12 distinct ordered starting designs.":
                raise
    raise ValueError("A library could not generate 12 distinct ordered starts.")


def stage(preflight):
    x, q = load_reference(INPUT / "candidate-grid.npz")
    basis = fingerprints(q)
    used_seeds = set(json.loads((INPUT / "prior-seeds.json").read_text()))
    spectra, values, starts, libraries, attempts = [], [], [], [], []
    for slot in range(LIBRARY_COUNT):
        for attempt in range(32):
            phase_seed, property_seed = (seed(slot, attempt, key) for key in ("phase", "property"))
            if phase_seed == property_seed or used_seeds.intersection((phase_seed, property_seed)):
                raise ValueError("A validation seed overlaps an existing draw.")
            used_seeds.update((phase_seed, property_seed))
            fractions = phase_map(x, phase_seed)
            scans = fractions @ basis
            scans /= scans.sum(axis=1, keepdims=True)
            y, *_ = property_values(x, fractions, property_seed)
            reason = qualify(fractions, scans, y)
            attempts.append({"library": slot, "attempt": attempt, "failure": reason})
            if reason is None:
                break
        else:
            raise ValueError("A fresh library failed the frozen acceptance rule.")
        spectra.append(scans)
        values.append(y)
        design, design_seed, start_retries = matched_starts(x, slot)
        starts.append(design)
        libraries.append({"id": f"tuned-d-{slot + 1:02d}", "phase_seed": str(phase_seed),
                          "property_seed": str(property_seed), "start_seed": design_seed, "attempt": attempt,
                          "start_seed_retries": start_retries})
    if np.shape(starts) != (LIBRARY_COUNT, START_COUNT, INITIAL):
        raise ValueError("The matched start array has the wrong shape.")
    dataset = array_archive(x2=x, q=q, xrd=spectra, y=values, starts=starts)
    manifest = {"seed_domain": SEED_DOMAIN, "reference_sha256": LIBRARY_SHA256,
                "dataset_sha256": hashlib.sha256(dataset).hexdigest(), "libraries": libraries,
                "attempts": attempts, "parity": preflight}
    write_bytes(OUTPUT / "fresh-d.npz", dataset)
    write_bytes(OUTPUT / "manifest.json", (json.dumps(manifest, indent=2, allow_nan=False) + "\n").encode())
