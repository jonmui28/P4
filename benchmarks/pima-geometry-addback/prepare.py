"""Stage exact replay inputs and frozen numerical workers from completed P4 references."""

import hashlib
import json
from pathlib import Path
import shutil
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
REFERENCE = ROOT.parent / "pima-shared-latent"
INPUT = ROOT / "runs/input"
APPROVAL = REFERENCE / "runs/_campaigns/p4-pima-shared-latent-replay-v1/charter.approval.json"


def stage():
    approval = json.loads(APPROVAL.read_text(encoding="utf-8"))["fingerprints"]
    pairs = {
        "runs/input/replay.npz": REFERENCE / "runs/input/replay.npz",
        "runs/input/manifest.json": REFERENCE / "runs/input/manifest.json",
        "runs/input/worker/sd_policy.py": REFERENCE / "runs/input/worker/sd_policy.py",
        "runs/input/worker/sd_study.py": REFERENCE / "runs/input/worker/sd_study.py",
    }
    for relative, source in pairs.items():
        expected = approval[f"source:{relative}"]
        if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Reference bytes differ for {relative}.")
        destination = ROOT / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        if not destination.exists():
            shutil.copyfile(source, destination)
        if hashlib.sha256(destination.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Destination bytes differ for {relative}.")
    head_path = ROOT.parent / "pima-property-head"
    head_state = head_path / "runs/_campaigns/p4-pima-property-head-replay-v1"
    head_approval = json.loads((head_state / "charter.approval.json").read_text())["fingerprints"]
    latent = (REFERENCE / "latent.py").read_bytes()
    original_controls = (head_path / "runs/input/archive-controls.json").read_bytes()
    if hashlib.sha256(latent).hexdigest() != approval["source:latent.py"]:
        raise ValueError("Frozen encoder differs from original approval.")
    if hashlib.sha256(original_controls).hexdigest() != head_approval["source:runs/input/archive-controls.json"]:
        raise ValueError("Frozen head diagnostic controls differ from approval.")
    reference_controls = json.loads(original_controls)
    start_choices = reference_controls["start_choices"]
    events = [json.loads(line) for line in (APPROVAL.parent / "events.jsonl").read_text().splitlines()]
    with ZipFile(APPROVAL.parent / "result.zip") as bundle:
        for event in events:
            if event["type"] != "completed":
                continue
            step = APPROVAL.parent / "steps" / f"{event['step']:04d}" / "response.json"
            raw = step.read_bytes()
            if raw != bundle.read(step.relative_to(REFERENCE).as_posix()):
                raise ValueError("Archived replay response differs from the original remote bundle.")
            response = json.loads(raw)
            choices = start_choices[str(response["start_id"])]
            for lib in response["libraries"]:
                for expected, row in zip(choices[lib["library"]], lib["checkpoints"], strict=True):
                    expected.append(row["choices"]["composition"])
    if len(start_choices) != 12 or sum(len(expected) == 3 for libraries in start_choices.values()
                                       for rows in libraries.values() for expected in rows) != 480:
        raise ValueError("Missing archive controls for one or more matched histories.")
    (ROOT / "latent.py").write_bytes(latent)
    (INPUT / "archive-controls.json").write_text(json.dumps(reference_controls, indent=2), encoding="utf-8")
    profile = INPUT / "ssh-target.json"
    previous = APPROVAL.parent / "ssh-job.json"
    profile.write_text(json.dumps(json.loads(previous.read_text(encoding="utf-8"))["target"],indent=2),encoding="utf-8")
    print("Staged the exact reference replay data and workers.")


if __name__ == "__main__":
    stage()
