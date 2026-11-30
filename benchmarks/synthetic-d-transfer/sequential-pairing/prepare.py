"""Draw, qualify, and freeze synthetic inputs without invoking an optimizer."""

import hashlib
import json
from pathlib import Path
import sys

import numpy as np

from settings import INITIAL, LIBRARY_COUNT, SEED_DOMAIN, START_COUNT, START_SEED

ROOT = Path(__file__).resolve().parent
TRANSFER = ROOT.parent
STAGE1 = TRANSFER.parent / "synthetic-d"
INPUT = ROOT / "runs/input"
sys.path.insert(0, str(TRANSFER))
from generate import LIBRARY_SHA256, REFERENCE, array_archive, fingerprints, load_reference, write_bytes
from transfer_models import phase_map, property_values

from development.prepare import starts_from_grid

POLICY_FILES = {
    "sd_policy.py": "2b36e0106e73c3ddb50a9add91699cbaf0317a43bdff379b2bd1ab2c0f6ea18b",
    "sd_study.py": "535457c81c9e29ef7f7552d9749adc324b85c89fc3ec1d7bc290ce9dafb29cc4",
}
MAX_ATTEMPTS = 32


def sha(data):
    return hashlib.sha256(data).hexdigest()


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


def stage():
    x, q = load_reference(REFERENCE)
    basis = fingerprints(q)
    previous = [json.loads((TRANSFER / name).read_text(encoding="utf-8"))
                for name in ("runs/input/manifest.json", "runs/transfer-v2/manifest.json")]
    used_seeds = {int(entry[key]) for manifest in previous for entry in manifest["libraries"]
                  for key in ("phase_seed", "property_seed")}
    spectra, values, starts, libraries, attempts = [], [], [], [], []
    for slot in range(LIBRARY_COUNT):
        for attempt in range(MAX_ATTEMPTS):
            phase_seed = seed(slot, attempt, "phase")
            property_seed = seed(slot, attempt, "property")
            if phase_seed == property_seed or used_seeds.intersection((phase_seed, property_seed)):
                raise ValueError("A confirmation seed overlaps an existing draw.")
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
            raise ValueError(f"Library {slot} did not meet the frozen acceptance rule.")
        spectra.append(scans)
        values.append(y)
        design_seed = START_SEED + slot
        starts.append(starts_from_grid(x, design_seed))
        libraries.append({"id": f"fresh-d-{slot + 1:02d}", "phase_seed": str(phase_seed),
                          "property_seed": str(property_seed), "start_seed": design_seed, "attempt": attempt})
    if np.shape(starts) != (LIBRARY_COUNT, START_COUNT, INITIAL):
        raise ValueError("The matched start array has the wrong shape.")
    dataset = array_archive(x2=x, q=q, xrd=spectra, y=values, starts=starts)
    manifest = {"seed_domain": SEED_DOMAIN, "reference_sha256": LIBRARY_SHA256,
                "dataset_sha256": sha(dataset), "libraries": libraries, "attempts": attempts,
                "frozen_worker_sha256": POLICY_FILES,
                "fixture_source_sha256": {
                    name: sha((TRANSFER / name).read_bytes())
                    for name in ("generate.py", "transfer_models.py", "development/prepare.py")
                }}
    for name, digest in POLICY_FILES.items():
        source = (STAGE1 / name).read_bytes()
        if sha(source) != digest:
            raise ValueError(f"The frozen Stage 1 source differs for {name}.")
        write_bytes(INPUT / "worker" / name, source)
    write_bytes(INPUT / "fresh-d.npz", dataset)
    write_bytes(INPUT / "manifest.json", (json.dumps(manifest, indent=2, allow_nan=False) + "\n").encode())
    print(f"Staged {len(libraries)} independently seeded libraries using {len(attempts)} validity checks.")


if __name__ == "__main__":
    stage()
