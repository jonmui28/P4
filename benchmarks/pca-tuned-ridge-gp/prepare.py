"""Stage exact replay inputs and the frozen PCA prediction controls from issue 16."""

import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
REFERENCE = ROOT.parent / "pima-cross-modal-holdout"
STATE = REFERENCE / "runs/_campaigns/p4-pima-cross-modal-holdout-v1"
ARCHIVE_SHA256 = "519102fd1b98709418703d7d306f64b07c59d0b0940b4ff0cea42761975d8f94"
CHECKPOINTS = (10, 20)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def stage_file(name, raw):
    path = ROOT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        if path.read_bytes() != raw:
            raise ValueError(f"Existing input differs: {name}.")
        return
    with path.open("xb") as handle:
        handle.write(raw)


def stage():
    fingerprints = json.loads((STATE / "charter.approval.json").read_text())["fingerprints"]
    for name in ("runs/input/replay.npz", "runs/input/manifest.json", "runs/input/worker/sd_policy.py"):
        raw = (REFERENCE / name).read_bytes()
        if sha(raw) != fingerprints[f"source:{name}"]:
            raise ValueError(f"Original replay input differs: {name}.")
        stage_file(name, raw)
    prior = ROOT.parent / "pca-structure-uncertainty"
    approval = prior / "runs/_campaigns/p4-pca-structure-uncertainty-v1/charter.approval.json"
    raw = (prior / "measurement.py").read_bytes()
    if sha(raw) != json.loads(approval.read_text())["fingerprints"]["measurement"]:
        raise ValueError("Issue 23 quadrature implementation differs from the approved source.")
    stage_file("runs/input/worker/ei_reference.py", raw)
    events = [json.loads(line) for line in (STATE / "events.jsonl").read_text().splitlines()]
    finished = [event for event in events if event["type"] == "completed"]
    if {event["step"] for event in finished} != set(range(1, 13)) or len(finished) != 12:
        raise ValueError("Expected twelve completed original replay blocks.")
    archive_path = STATE / "result.zip"
    if sha(archive_path.read_bytes()) != ARCHIVE_SHA256:
        raise ValueError("Original Locust archive checksum differs.")
    controls = {}
    with ZipFile(archive_path) as archive:
        for event in finished:
            step = STATE / "steps" / f"{event['step']:04d}"
            response_path = step / "response.json"
            raw = archive.read(response_path.relative_to(REFERENCE).as_posix())
            if raw != response_path.read_bytes() or sha((step / "result.json").read_bytes()) != event["result_sha256"]:
                raise ValueError("Original forecast or result differs from the verified archive.")
            response = json.loads(raw)
            controls[str(response["start_id"])] = {
                lib["library"]: {str(row["checkpoint"]): {
                    "eligible": row["eligible"], **row["property"]["pca"]}
                    for row in lib["checkpoints"] if row["checkpoint"] in CHECKPOINTS}
                for lib in response["libraries"]
            }
    if set(controls) != {str(start) for start in range(12)} or any(
        len(block) != 8 or any(set(rows) != {"10", "20"} for rows in block.values())
        for block in controls.values()
    ):
        raise ValueError("Expected 192 archived PCA controls.")
    raw = json.dumps(controls, allow_nan=False, separators=(",", ":")) + "\n"
    stage_file("runs/input/pca-controls.json", raw.encode())
    target = json.loads((STATE / "ssh-job.json").read_text())["target"]
    stage_file("runs/input/ssh-target.json", (json.dumps(target, indent=2) + "\n").encode())
    print("Staged 192 verified PCA reference predictions.")


if __name__ == "__main__":
    stage()
