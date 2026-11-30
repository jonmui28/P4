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
    archive_state = APPROVAL.parent
    summary = json.loads((archive_state / "summary/summary.json").read_text(encoding="utf-8"))
    gains = summary["pooled"]
    events = [json.loads(line) for line in (archive_state / "events.jsonl").read_text(encoding="utf-8").splitlines()]
    completed = [item for item in events if item["type"] == "completed"]
    if len(completed) != 12:
        raise ValueError("The original replay is incomplete.")
    choices = {}
    with ZipFile(archive_state / "result.zip") as bundle:
        for event in completed:
            step = archive_state / "steps" / f"{event['step']:04d}"
            raw = (step / "response.json").read_bytes()
            assert raw == bundle.read((step / "response.json").relative_to(REFERENCE).as_posix())
            assert hashlib.sha256((step / "result.json").read_bytes()).hexdigest() == event["result_sha256"]
            response = json.loads(raw)
            choices[str(response["start_id"])] = {
                library["library"]: [[row["choices"]["paired_latent"], row["choices"]["masked_latent"]]
                                     for row in library["checkpoints"]]
                for library in response["libraries"]
            }
    receipt = {"start_choices": choices, "threshold_pp": {
        "paired_gp_to_head": -gains["composition"]["mean_gain_pp"] / 2,
        "masked_gp_to_head": (gains["masked_latent"]["mean_gain_pp"] - gains["composition"]["mean_gain_pp"]) / 2,
    }}
    (INPUT / "archive-controls.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    latent_source = REFERENCE / "latent.py"
    if hashlib.sha256(latent_source.read_bytes()).hexdigest() != approval["source:latent.py"]:
        raise ValueError("Source of the original encoder does not match its approval.")
    shutil.copyfile(latent_source, ROOT / "latent.py")
    profile = INPUT / "ssh-target.json"
    previous = APPROVAL.parent / "ssh-job.json"
    profile.write_text(json.dumps(json.loads(previous.read_text(encoding="utf-8"))["target"],indent=2),encoding="utf-8")
    print("Staged the exact reference replay data and workers.")


if __name__ == "__main__":
    stage()
