"""Generate frozen Synthetic D transfer fixtures without running an optimizer."""

import argparse
import hashlib
import io
import json
import os
import tempfile
from pathlib import Path

import numpy as np

from transfer_models import SPLITS, START_STREAMS, phase_map, property_values, verify_library, verify_split

ROOT = Path(__file__).resolve().parent
REFERENCE = ROOT.parent / "synthetic-d/runs/input/synthetic-d.npz"
LIBRARY_SHA256 = "c946f0a06782fa35c8c3f2a226bcd9aae522e345a9c9b945841dcd40565d7eb6"
PHASE_PEAKS = (
    ((18.0, 1.00, 1.4), (31.0, 0.62, 1.7), (45.0, 0.38, 1.5), (58.0, 0.72, 1.8), (72.0, 0.31, 2.0)),
    ((22.0, 0.58, 1.7), (31.8, 1.00, 1.5), (39.0, 0.42, 1.8), (55.0, 0.68, 1.6), (67.0, 0.36, 2.0)),
    ((15.5, 0.44, 1.8), (28.0, 0.71, 1.6), (45.7, 1.00, 1.5), (62.0, 0.59, 1.9), (76.0, 0.47, 1.8)),
)


def write_bytes(path, payload):
    if path.exists():
        if path.read_bytes() != payload:
            raise ValueError(f"Existing generated artifact differs: {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as directory:
        temporary = Path(directory) / "fixture"
        temporary.write_bytes(payload)
        try:
            os.link(temporary, path)
        except FileExistsError:
            if path.read_bytes() != payload:
                raise ValueError(f"Existing generated artifact differs: {path}") from None


def array_archive(**arrays):
    output = io.BytesIO()
    np.savez_compressed(output, **arrays)
    return output.getvalue()


def load_reference(path):
    reference_bytes = path.read_bytes()
    digest = hashlib.sha256(reference_bytes).hexdigest()
    if digest != LIBRARY_SHA256:
        raise ValueError("The input is not the frozen Synthetic D candidate library.")
    with np.load(io.BytesIO(reference_bytes), allow_pickle=False) as reference:
        x = reference["x2"].copy()
        grid = reference["q"].copy()
    if (x.shape != (177, 3) or grid.shape != (281,) or len(np.unique(x, axis=0)) != len(x)
            or not np.isfinite(x).all() or np.any(x < 0) or not np.allclose(x.sum(axis=1), 1)
            or not np.allclose(grid, np.linspace(10, 80, 281))):
        raise ValueError("The reference composition or diffraction grid differs from Synthetic D.")
    return x, grid


def fingerprints(grid):
    patterns = np.zeros((3, len(grid)), dtype=float)
    for i, peaks in enumerate(PHASE_PEAKS):
        for center, height, fwhm in peaks:
            sigma = fwhm / (2 * np.sqrt(2 * np.log(2)))
            patterns[i] += height * np.exp(-0.5 * ((grid - center) / sigma)**2)
    return patterns / (patterns.sum(axis=1, keepdims=True) + 1e-12)


def checksum(payload):
    return hashlib.sha256(payload).hexdigest()


def stage_libraries(reference, output):
    x, grid = load_reference(reference)
    basis = fingerprints(grid)
    singular = np.linalg.svd(basis[1:] - basis[:1], compute_uv=False)
    if singular[1] < 1e-6 * singular[0]:
        raise ValueError("The fixed phase fingerprints lack two independent contrasts.")
    common = Path("common.npz")
    files = {common: array_archive(x2=x, q=grid, fingerprints=basis, candidate_id=np.arange(len(x)))}
    phase_seeds = [seed for split in SPLITS.values() for seed in split["phase"]]
    property_seeds = [seed for split in SPLITS.values() for seed in split["property"]]
    if len(set(phase_seeds + property_seeds)) != len(phase_seeds + property_seeds):
        raise ValueError("Generator seeds must be unique across splits and roles.")
    manifest = {
        "schema_version": 1, "reference_sha256": LIBRARY_SHA256, "common": common.as_posix(),
        "common_sha256": checksum(files[common]), "splits": {}, "libraries": [],
    }
    all_properties = []
    for split, seeds in SPLITS.items():
        maps = []
        landscapes = {}
        individual = {}
        for i, phase_seed in enumerate(seeds["phase"]):
            fractions = phase_map(x, phase_seed)
            maps.append(fractions)
            scans = fractions @ basis
            xrd = Path(split) / "maps" / f"phase-{phase_seed}.npz"
            oracle = Path(split) / "evaluator" / f"phase-{phase_seed}-truth.npz"
            files[xrd] = array_archive(x1=scans)
            files[oracle] = array_archive(phase_fractions=fractions)
            for j, property_seed in enumerate(seeds["property"]):
                library_id = f"{split}-p{phase_seed}-y{property_seed}"
                objective = property_values(x, fractions, property_seed)
                y = objective[0]
                individual[library_id] = verify_library(library_id, fractions, scans, objective)
                if any(np.allclose(y, previous, rtol=0, atol=1e-12) for previous in all_properties):
                    individual[library_id].append("duplicate_property_landscape")
                all_properties.append(y)
                landscapes[i, j] = y
                target = Path(split) / "evaluator" / f"p{phase_seed}-y{property_seed}.npz"
                files[target] = array_archive(y=y)
                manifest["libraries"].append({
                    "id": library_id, "split": split, "phase_seed": phase_seed,
                    "property_seed": property_seed, "rows": len(x), "xrd_channels": len(grid),
                    "xrd": xrd.as_posix(), "phase_truth": oracle.as_posix(), "property": target.as_posix(),
                    "sha256": {entry.as_posix(): checksum(files[entry]) for entry in (xrd, oracle, target)},
                })
        validation = verify_split(x, maps, landscapes)
        validation["individual"] = individual
        readiness = not (validation["failures"] or any(individual.values()))
        detail = Path(split) / "evaluator" / "geometry-audit.json"
        files[detail] = (json.dumps(validation, indent=2, allow_nan=False) + "\n").encode("utf-8")
        manifest["splits"][split] = {
            "geometry_gate_passed": readiness, "geometry_audit": detail.as_posix(),
            "geometry_audit_sha256": checksum(files[detail]), "phase_seeds": list(seeds["phase"]),
            "property_seeds": list(seeds["property"]), "planned_start_seed": START_STREAMS[split],
        }
    files[Path("manifest.json")] = (json.dumps(manifest, indent=2, allow_nan=False) + "\n").encode("utf-8")
    for relative, data in files.items():
        target = output / relative
        if target.exists() and target.read_bytes() != data:
            raise ValueError(f"Existing generated artifact differs: {target}")
    for relative, data in files.items():
        write_bytes(output / relative, data)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, default=REFERENCE)
    parser.add_argument("--output", type=Path, default=ROOT / "runs/input")
    args = parser.parse_args()
    manifest = stage_libraries(args.reference, args.output)
    for split, profile in manifest["splits"].items():
        count = sum(entry["split"] == split for entry in manifest["libraries"])
        print(f"{count} {split} libraries. Prespecified geometry gate passed: {profile['geometry_gate_passed']}")
    print(args.output / "manifest.json")


if __name__ == "__main__":
    main()
