"""Freeze the measured replay starts, archived comparator and #39 policy."""

from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parent


def main(benchmarks):
    measured = benchmarks / "p4-nbvmno-sequential-pairing"
    measured_state = "runs/_campaigns/p4-nbvmno-sequential-pairing-v1"
    synthetic = benchmarks / "p4-pima-sequential-ei"
    synthetic_state = synthetic / "runs/_campaigns/p4-pima-sequential-ei-v1"
    pins = json.loads((synthetic_state / "charter.approval.json").read_bytes())["fingerprints"]
    output = ROOT / "runs/input"
    output.mkdir(parents=True, exist_ok=True)
    for source, destination, key in (
        ("historical_worker.py", "pima_policy.py", "source:historical_worker.py"),
        ("reference_model.py", "reference_model.py", "source:reference_model.py"),
        ("runs/input/legacy-controls.json", "legacy-controls.json", "source:runs/input/legacy-controls.json"),
        ("runs/input/calibration.json", "calibration.json", "source:runs/input/calibration.json"),
    ):
        raw = (synthetic / source).read_bytes()
        if sha256(raw).hexdigest() != pins[key]:
            raise ValueError(f"The #39 material changed: {source}.")
        (output / destination).write_bytes(raw)
    approval = json.loads((measured / measured_state / "charter.approval.json").read_bytes())["fingerprints"]
    locator = (measured / "runs/input/archive-locator.json").read_bytes()
    if sha256(locator).hexdigest() != approval["source:runs/input/archive-locator.json"]:
        raise ValueError("The frozen #32 measured archive location changed.")
    (output / "archive-locator.json").write_bytes(locator)
    target = json.loads((measured / measured_state / "ssh-job.json").read_bytes())["target"]
    target.update(minutes=85, memory_mb=3072)
    (output / "ssh-target.json").write_text(json.dumps(target), encoding="utf-8")
    priors = []
    archive = measured / measured_state / "result.zip"
    with ZipFile(archive) as evidence:
        for batch in range(6):
            raw = evidence.read(f"{measured_state}/steps/{batch + 1:04d}/response.json")
            parsed = json.loads(raw)
            if parsed["batch"] != batch:
                raise ValueError("The #32 blocks are incorrectly ordered.")
            for block in parsed["blocks"]:
                indices = [row["candidate"] for row in block["trajectories"]["composition"][:20]]
                y = [row["property"] for row in block["trajectories"]["composition"][:20]]
                if block["start"] != len(priors) or block["initial"] != indices[:10] or len(set(indices)) != 20:
                    raise ValueError("The archived baseline does not match the starting design.")
                priors.append({"start": block["start"], "initial": block["initial"], "ids": indices, "y": y})
    if len(priors) != 24 or len({tuple(sorted(row["initial"])) for row in priors}) != 24:
        raise ValueError("Exactly 24 distinct starts are required.")
    start_manifest = {"issue": 32, "result_archive_sha256": sha256(archive.read_bytes()).hexdigest(), "starts": priors}
    (output / "baseline.json").write_text(json.dumps(start_manifest, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
