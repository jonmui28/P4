"""Stage fixed composition-only histories and exact policy and generator sources."""

import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
SYNTH = ROOT.parent / "synthetic-d-transfer/sequential-tuned-structure"
REAL = ROOT.parent / "experimental-structure-replay"
SYNTH_ID = "p4-synthetic-d-sequential-tuned-structure-v2"
REAL_ID = "p4-experimental-structure-replay-v1"
ARCHIVE_HASHES = {
    SYNTH_ID: "a84a83f33034a0a1275268ac86c6ba9f41ba20feb71825040780df800d512d14",
    REAL_ID: "bca4a6555121b0e11309f40ad6e36430fa31ce274f6e5750562fb7d1fc270996",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def stage_file(name, raw):
    path = INPUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        if path.read_bytes() != raw:
            raise ValueError(f"Existing replay input differs: {name}.")
        return
    with path.open("xb") as handle:
        handle.write(raw)


def checked_result(state, campaign_id):
    path = state / "result.zip"
    if sha(path.read_bytes()) != ARCHIVE_HASHES[campaign_id]:
        raise ValueError("Original result archive differs.")
    return ZipFile(path)


def history(response, as_real):
    source_key, name_key = ("tasks", "task") if as_real else ("libraries", "library")
    return {
        lib[name_key]: [entry["candidate"] for entry in lib["trajectories"]["composition"][:20]]
        for lib in response[source_key] if not as_real or lib[name_key] == "nbvmno_gap"
    }


def stage():
    synth_state = SYNTH / "runs/_campaigns" / SYNTH_ID
    real_state = REAL / "runs/_campaigns" / REAL_ID
    approval = json.loads((synth_state / "charter.approval.json").read_text())["fingerprints"]
    for name in ("sd_policy.py", "tuned_reference.py", "ei_reference.py", "transfer_models.py", "generate.py"):
        relative = f"runs/input/worker/{name}"
        raw = (SYNTH / relative).read_bytes()
        if sha(raw) != approval[f"source:{relative}"]:
            raise ValueError("Frozen policy or generator differs.")
        stage_file(f"worker/{name}", raw)
    records = {}
    for root, state, campaign_id, count, as_real in (
        (SYNTH, synth_state, SYNTH_ID, 12, False), (REAL, real_state, REAL_ID, 24, True)
    ):
        relative = state.relative_to(root)
        with checked_result(state, campaign_id) as archive:
            if not as_real:
                manifest = archive.read((relative / "summary/library-manifest.json").as_posix())
                fixture = archive.read((relative / "summary/fresh-d.npz").as_posix())
                if sha(fixture) != json.loads(manifest)["dataset_sha256"]:
                    raise ValueError("Synthetic fixture checksum differs from its manifest.")
                stage_file("synthetic.npz", fixture)
                stage_file("synthetic-manifest.json", manifest)
            for step in range(1, count + 1):
                response = json.loads(archive.read((relative / f"steps/{step:04d}/response.json").as_posix()))
                if response["start_id"] != step - 1:
                    raise ValueError("Archive start order differs.")
                records.setdefault(str(step-1), {}).update(history(response, as_real))
    if any(len(v) != (9 if int(k)<12 else 1) for k,v in records.items()):
        raise ValueError("Expected all synthetic and experimental start histories.")
    stage_file("histories.json", (json.dumps(records, indent=2)+"\n").encode())
    locator = (REAL/"runs/input/archive-locator.json").read_bytes()
    previous = json.loads((real_state/"charter.approval.json").read_text())["fingerprints"]
    if sha(locator) != previous["source:runs/input/archive-locator.json"]:
        raise ValueError("Measured archive locator differs.")
    stage_file("archive-locator.json", locator)
    target = json.loads((synth_state/"ssh-job.json").read_text())["target"]
    stage_file("ssh-target.json", (json.dumps(target,indent=2)+"\n").encode())
    print("Staged 192 Synthetic D and 48 measured matched prefixes.")


if __name__ == "__main__":
    stage()
