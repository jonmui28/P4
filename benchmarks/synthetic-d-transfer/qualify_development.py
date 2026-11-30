"""Qualify a fresh development family while preserving the v1 holdback."""

import argparse
from itertools import product
import io
import json
import os
import platform
from pathlib import Path

import numpy as np
import scipy

from generate import ROOT, array_archive, checksum, write_bytes
from transfer_models import phase_map, property_values, verify_library, verify_split

FROZEN = ROOT / "runs/input"
OUTPUT = ROOT / "runs/transfer-v2"
SEED_DOMAIN = "p4-synthetic-d-transfer/v2/development"
MAX_ATTEMPTS = 32


def attempt_seed(attempt, kind, index):
    key = f"{SEED_DOMAIN}/{attempt}/{kind}/{index}"
    return int(checksum(key.encode("ascii"))[:16], 16)


def json_bytes(data):
    return (json.dumps(data, indent=2, allow_nan=False) + "\n").encode("utf-8")


def checked_artifact(directory, name, digest):
    path = (directory / name).resolve()
    if not path.is_relative_to(directory.resolve()):
        raise ValueError(f"Artifact path escapes its fixture directory: {name}")
    payload = path.read_bytes()
    if checksum(payload) != digest:
        raise ValueError(f"Pinned fixture checksum differs: {name}")
    return path, payload


def inspect_v1(frozen):
    provenance = json.loads((frozen / "generator-provenance.json").read_text(encoding="utf-8"))
    for name, digest in provenance["source_sha256"].items():
        checked_artifact(ROOT, name, digest)
    _, manifest = checked_artifact(frozen, "manifest.json", provenance["manifest_sha256"])
    original = json.loads(manifest)
    if (provenance["fixture_family"] != "synthetic-d-transfer-v1"
            or original["schema_version"] != 1
            or not original["splits"]["holdback"]["geometry_gate_passed"]):
        raise ValueError("A frozen v1 family with a passing holdback is required.")
    _, payload = checked_artifact(frozen, original["common"], original["common_sha256"])
    with np.load(io.BytesIO(payload), allow_pickle=False) as common:
        x, patterns = common["x2"], common["fingerprints"]
    return original, provenance["manifest_sha256"], x, patterns


def build_attempt(x, patterns, number, seeds):
    prefix = f"attempts/{number:03d}"
    maps, landscapes, individual = [], {}, {}
    artifacts, libraries = {}, []
    for i, phase_seed in enumerate(seeds["phase"]):
        fractions = phase_map(x, phase_seed)
        maps.append(fractions)
        scans = fractions @ patterns
        xrd = f"{prefix}/maps/phase-{i + 1}.npz"
        truth = f"{prefix}/evaluator/phase-{i + 1}-truth.npz"
        artifacts[xrd] = array_archive(x1=scans)
        artifacts[truth] = array_archive(phase_fractions=fractions)
        for j, property_seed in enumerate(seeds["property"]):
            name = f"development-v2-a{number:03d}-m{i + 1}-p{j + 1}"
            objective = property_values(x, fractions, property_seed)
            y = objective[0]
            individual[name] = verify_library(name, fractions, scans, objective)
            if any(np.allclose(y, previous, rtol=0, atol=1e-12) for previous in landscapes.values()):
                individual[name].append("duplicate_property_landscape")
            landscapes[i, j] = y
            target = f"{prefix}/evaluator/phase-{i + 1}-property-{j + 1}.npz"
            artifacts[target] = array_archive(y=y)
            libraries.append({
                "id": name, "split": "development", "phase_seed": str(phase_seed),
                "property_seed": str(property_seed), "rows": len(x), "xrd_channels": scans.shape[1],
                "xrd": xrd, "phase_truth": truth, "property": target,
                "sha256": {entry: checksum(artifacts[entry]) for entry in (xrd, truth, target)},
            })
    audit = verify_split(x, maps, landscapes)
    audit["individual"] = individual
    audit["passed"] = not (audit["failures"] or any(individual.values()))
    audit["attempt"] = number
    audit["seeds"] = {kind: list(map(str, values)) for kind, values in seeds.items()}
    audit["seed_inputs"] = {kind: [f"{SEED_DOMAIN}/{number}/{kind}/{i}" for i in (1, 2)] for kind in seeds}
    audit["artifact_sha256"] = {name: checksum(payload) for name, payload in artifacts.items()}
    audit_path = f"{prefix}/geometry-audit.json"
    artifacts[audit_path] = json_bytes(audit)
    return audit, audit_path, artifacts, libraries


def reference_holdback(frozen, output, original):
    source = original["splits"]["holdback"]
    audit, _ = checked_artifact(frozen, source["geometry_audit"], source["geometry_audit_sha256"])
    holdback = []
    for library in original["libraries"]:
        if library["split"] != "holdback":
            continue
        paths = {}
        for name in ("xrd", "phase_truth", "property"):
            previous = library[name]
            path, _ = checked_artifact(frozen, previous, library["sha256"][previous])
            paths[name] = Path(os.path.relpath(path, output)).as_posix()
        holdback.append({
            **library, **paths,
            "sha256": {paths[name]: library["sha256"][library[name]] for name in paths},
        })
    if len(holdback) != 4:
        raise ValueError("The frozen holdback needs four libraries.")
    return {**source, "geometry_audit": Path(os.path.relpath(audit, output)).as_posix()}, holdback


def qualify(frozen, output):
    original, original_digest, x, patterns = inspect_v1(frozen)
    blocked_seeds = {
        int(seed) for settings in original["splits"].values()
        for field in ("phase_seeds", "property_seeds") for seed in settings[field]
    }
    history = []
    qualified = None
    for number in range(1, MAX_ATTEMPTS + 1):
        keys = product(("phase", "property"), (1, 2))
        drawn = {(kind, index): attempt_seed(number, kind, index) for kind, index in keys}
        if len(set(drawn.values())) != 4 or blocked_seeds.intersection(drawn.values()):
            raise ValueError(f"Seed collision in version 2 attempt {number}.")
        blocked_seeds.update(drawn.values())
        seeds = {kind: [drawn[kind, index] for index in (1, 2)] for kind in ("phase", "property")}
        try:
            audit, audit_path, artifacts, libraries = build_attempt(x, patterns, number, seeds)
        except (ValueError, RuntimeError, FloatingPointError) as error:
            error_path = output / f"attempts/{number:03d}/qualification-error.json"
            write_bytes(error_path, json_bytes({
                "attempt": number, "seeds": {kind: list(map(str, values)) for kind, values in seeds.items()},
                "error": str(error), "status": "incomplete",
            }))
            raise
        for relative, payload in artifacts.items():
            write_bytes(output / relative, payload)
        entry = {"attempt": number, "passed": audit["passed"], "seeds": audit["seeds"],
                 "geometry_audit": audit_path, "geometry_audit_sha256": checksum(artifacts[audit_path])}
        history.append(entry)
        if audit["passed"]:
            qualified = (entry, libraries)
            break
    ledger = "qualification.json"
    write_bytes(output / ledger, json_bytes({"seed_domain": SEED_DOMAIN, "max_attempts": MAX_ATTEMPTS,
                                              "first_passing_attempt": qualified[0]["attempt"] if qualified else None,
                                              "attempts": history, "counted_operations": 9 * len(history)}))
    if qualified is None:
        raise RuntimeError(f"No development family passed in {MAX_ATTEMPTS} attempts. See {output / ledger}.")
    entry, development = qualified
    holdback, holdback_libraries = reference_holdback(frozen, output, original)
    manifest = {
        "schema_version": 2, "fixture_family": "synthetic-d-transfer-v2",
        "status": "qualified_for_researcher_review", "execution_authorized": False,
        "runtime": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__},
        "reference_sha256": original["reference_sha256"],
        "common": Path(os.path.relpath(frozen / original["common"], output)).as_posix(),
        "common_sha256": original["common_sha256"],
        "v1_manifest": Path(os.path.relpath(frozen / "manifest.json", output)).as_posix(),
        "v1_manifest_sha256": original_digest, "qualification": ledger,
        "source_sha256": {name: checksum((ROOT / name).read_bytes()) for name in
                           ("qualify_development.py", "generate.py", "transfer_models.py")},
        "splits": {
            "development": {
                "geometry_gate_passed": True, "attempt": entry["attempt"],
                "geometry_audit": entry["geometry_audit"], "geometry_audit_sha256": entry["geometry_audit_sha256"],
                "phase_seeds": entry["seeds"]["phase"], "property_seeds": entry["seeds"]["property"],
                "planned_start_seed": original["splits"]["development"]["planned_start_seed"],
            },
            "holdback": holdback,
        },
        "libraries": development + holdback_libraries,
    }
    write_bytes(output / "manifest.json", json_bytes(manifest))
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen", type=Path, default=FROZEN)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    manifest = qualify(args.frozen, args.output)
    print(f"Development passed on attempt {manifest['splits']['development']['attempt']}.")
    print("Combined manifest contains four passing development and four frozen passing holdback libraries.")
    print(args.output / "manifest.json")


if __name__ == "__main__":
    main()
