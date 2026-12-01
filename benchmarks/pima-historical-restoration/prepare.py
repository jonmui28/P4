"""Stage immutable historical and matched P4 inputs for the restoration replay."""

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
REFERENCE = ROOT.parent / "pima-cross-modal-holdout"
STATE = REFERENCE / "runs/_campaigns/p4-pima-cross-modal-holdout-v1"
LEGACY_PREFIX = "PIMA_oracle_ablation_N0_10_T60_R50/Synthetic_D/pima_full_ungated/"
LEGACY_ARRAY = "c946f0a06782fa35c8c3f2a226bcd9aae522e345a9c9b945841dcd40565d7eb6"
LEGACY_CONFIG = "900878cea219e5ada447aa915ae8d77aef8ef408c55dbbc6cd83c2eaabf05487"


def digest(content):
    return hashlib.sha256(content).hexdigest()


def historical_inputs(path):
    with ZipFile(path) as archive:
        dataset = archive.read(LEGACY_PREFIX + "candidate_library_used.npz")
        raw_config = archive.read(LEGACY_PREFIX + "run_config.json")
        if digest(dataset) != LEGACY_ARRAY or digest(raw_config) != LEGACY_CONFIG:
            raise ValueError("Historical archive data or configuration differs from the frozen reference.")
        config = json.loads(raw_config)
        if config["method"] != "pima_full_ungated" or config["gate_alpha"] != 1:
            raise ValueError("Expected the original ungated reference.")
        anchors = []
        prefix = LEGACY_PREFIX + "N0_10/"
        for pair in range(1, 13):
            matches = [name for name in archive.namelist() if re.fullmatch(
                re.escape(prefix) + rf"trajectory_pair_{pair:02d}_seed_\d+\.csv", name)]
            if len(matches) != 1:
                raise ValueError(f"Missing or repeated historical pair {pair}.")
            raw = archive.read(matches[0])
            rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
            init = [int(row["CandidateIndex0"]) for row in rows[:10]]
            first = rows[10]
            if init != config["reference_config"]["fixed_initial_indices0"] or first["Experiment"] != "11":
                raise ValueError("Archived historical first-decision row differs from the expected start.")
            anchors.append({"pair": pair, "seed": int(first["RandomSeed"]), "candidate": int(first["CandidateIndex0"]),
                            "mean": float(first["PIMAPredictiveMuStdUnits"]), "std": float(first["PIMAPredictiveStdStdUnits"]),
                            "trajectory_sha256": digest(raw)})
    return dataset, {"config": config, "anchors": anchors}


def stage(archive):
    legacy_data, record = historical_inputs(archive)
    approved = json.loads((STATE / "charter.approval.json").read_text(encoding="utf-8"))["fingerprints"]
    paths = {}
    for name in ("runs/input/replay.npz", "runs/input/manifest.json"):
        raw = (REFERENCE / name).read_bytes()
        if digest(raw) != approved[f"source:{name}"]:
            raise ValueError(f"Matched P4 input differs for {name}.")
        paths[name] = raw
    baseline = STATE / "summary/matched-prefixes.csv"
    with ZipFile(STATE / "result.zip") as original:
        baseline_bytes = baseline.read_bytes()
        if baseline_bytes != original.read(baseline.relative_to(REFERENCE).as_posix()):
            raise ValueError("Matched baseline CSV differs from the original Locust result.")
    score_source = (REFERENCE / "score.py").read_bytes()
    if digest(score_source) != approved["execution:score"]:
        raise ValueError("The original matched scoring source differs from its approval.")
    paths.update({
        "runs/input/legacy-array.npz": legacy_data,
        "runs/input/legacy-controls.json": (json.dumps(record, indent=2) + "\n").encode(),
        "runs/input/p4-matched-prefixes.csv": baseline_bytes,
        "runs/input/worker/baseline_score.py": score_source,
        "runs/input/ssh-target.json": (STATE / "ssh-job.json").read_bytes(),
    })
    paths["runs/input/ssh-target.json"] = (json.dumps(json.loads(paths["runs/input/ssh-target.json"])["target"], indent=2) + "\n").encode()
    for name, data in paths.items():
        destination = ROOT / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.is_file():
            if destination.read_bytes() != data:
                raise ValueError(f"Existing staged input differs for {name}.")
        else:
            with destination.open("xb") as f:
                f.write(data)
    print("Verified original Synthetic D anchors and the exact archived P4 baseline inputs and metrics.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    stage(parser.parse_args().archive)
