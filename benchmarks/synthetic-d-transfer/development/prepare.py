"""Stage only the v2 development inputs and the pinned Stage 1 implementation."""

import hashlib
import io
import json
from pathlib import Path

import numpy as np
from scipy.spatial.distance import cdist

ROOT = Path(__file__).resolve().parent
TRANSFER = ROOT.parent
MANIFEST = TRANSFER / "runs/transfer-v2/manifest.json"
STAGE1 = TRANSFER.parent / "synthetic-d"
STAGE1_APPROVAL = STAGE1 / "runs/_campaigns/p4-synthetic-d-ablation-v1/charter.approval.json"
PYTHON_FILES = ("sd_policy.py", "sd_study.py", "score.py")
INPUT = ROOT / "runs/input"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verified(path, digest):
    data = path.read_bytes()
    if sha(data) != digest:
        raise ValueError(f"Checksum differs for {path.name}.")
    return data


def archive_entry(base, relative, digest):
    path = (base / relative).resolve()
    if not path.is_relative_to((TRANSFER / "runs").resolve()):
        raise ValueError(f"Fixture path is outside the transfer workspace: {relative}")
    return np.load(io.BytesIO(verified(path, digest)), allow_pickle=False)


def starts_from_grid(x, seed):
    distances = cdist(x, x, "sqeuclidean")
    designs = []
    for start_id in range(12):
        rng = np.random.default_rng(np.random.SeedSequence([seed, start_id]))
        selected = [int(rng.integers(len(x)))]
        while len(selected) < 10:
            nearest = distances[selected].min(axis=0)
            nearest[selected] = -1
            ties = np.flatnonzero(np.isclose(nearest, nearest.max(), rtol=0, atol=1e-14))
            selected.append(int(rng.choice(ties)))
        designs.append(selected)
    if len({tuple(design) for design in designs}) != 12:
        raise ValueError("The frozen schedule needs 12 distinct ordered starting designs.")
    return np.array(designs)


def stage():
    raw = MANIFEST.read_bytes()
    manifest = json.loads(raw)
    development = manifest["splits"]["development"]
    selected = [entry for entry in manifest["libraries"] if entry["split"] == "development"]
    if (manifest["fixture_family"] != "synthetic-d-transfer-v2" or not development["geometry_gate_passed"]
            or development["attempt"] != 3 or len(selected) != 4):
        raise ValueError("The approved development design needs the four qualified attempt-3 fixtures.")
    if len({entry["id"] for entry in selected}) != 4:
        raise ValueError("Development library IDs must be unique.")
    with archive_entry(MANIFEST.parent, manifest["common"], manifest["common_sha256"]) as common:
        x = common["x2"]
        ids = common["candidate_id"]
    if (x.shape != (177, 3) or not np.array_equal(ids, np.arange(len(x)))
            or np.any(x < 0) or not np.allclose(x.sum(axis=1), 1)):
        raise ValueError("Composition array or ordered candidate IDs differ from the design.")
    starts = starts_from_grid(x, development["planned_start_seed"])
    case_metadata, spectra, outcomes, phases = [], [], [], []
    for entry in selected:
        indexes = (development["phase_seeds"].index(entry["phase_seed"]),
                   development["property_seeds"].index(entry["property_seed"]))
        case_metadata.append({"id": entry["id"], "phase_index": indexes[0] + 1,
                              "property_index": indexes[1] + 1, "fixture_sha256": entry["sha256"]})
        for field, array, target in (("xrd", "x1", spectra), ("property", "y", outcomes),
                                     ("phase_truth", "phase_fractions", phases)):
            relative = entry[field]
            with archive_entry(MANIFEST.parent, relative, entry["sha256"][relative]) as source:
                target.append(source[array])
    if sorted((case["phase_index"], case["property_index"]) for case in case_metadata) != [
        (1, 1), (1, 2), (2, 1), (2, 2)
    ]:
        raise ValueError("The development family must cover the four crossed cells.")
    if (np.shape(spectra) != (4, 177, 281) or np.shape(outcomes) != (4, 177)
            or np.shape(phases) != (4, 177, 3)
            or not all(np.isfinite(a).all() for a in (spectra, outcomes, phases))
            or np.any(np.array(spectra) < 0) or np.any(np.array(phases) < 0)
            or not np.allclose(np.sum(spectra, axis=2), 1) or not np.allclose(np.sum(phases, axis=2), 1)
            or np.any(np.ptp(outcomes, axis=1) <= 0)):
        raise ValueError("The four candidate libraries do not meet the worker data contract.")
    approval = json.loads(STAGE1_APPROVAL.read_text(encoding="utf-8"))
    sources = {"score.py": "execution:score", "sd_policy.py": "source:sd_policy.py",
               "sd_study.py": "source:sd_study.py"}
    files = {INPUT / "worker" / name: verified(STAGE1 / name, approval["fingerprints"][key])
             for name, key in sources.items()}
    dataset = io.BytesIO()
    np.savez_compressed(dataset, x2=x, xrd=spectra, y=outcomes, phase_fractions=phases, starts=starts)
    files[INPUT / "development.npz"] = dataset.getvalue()
    metadata = {"split": "development", "attempt": 3, "fixture_manifest_sha256": sha(raw),
                "start_seed": development["planned_start_seed"], "libraries": case_metadata,
                "stage1_charter_sha256": approval["charter_sha256"]}
    files[INPUT / "manifest.json"] = (json.dumps(metadata, indent=2, allow_nan=False) + "\n").encode()
    for path, data in files.items():
        if path.exists() and path.read_bytes() != data:
            raise ValueError(f"Already-staged input differs: {path.name}")
    for path, data in files.items():
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as handle:
                handle.write(data)
    print("Verified 4 development libraries, 12 common starts, and 3 pinned Stage 1 modules.")


if __name__ == "__main__":
    stage()
