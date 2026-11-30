"""Verify P4's archived composition-only traces and stage them for fixed-history replay."""

import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np

ROOT = Path(__file__).resolve().parent
BENCHMARKS = ROOT.parent
REFERENCE = BENCHMARKS / "synthetic-d-transfer/sequential-pairing"
PARENT_ID = "p4-synthetic-d-sequential-pairing-v1"
PARENT_STATE = REFERENCE / "runs/_campaigns" / PARENT_ID
OUTPUT = ROOT / "runs/input"


def digest(value):
    return hashlib.sha256(value).hexdigest()


def stage_bytes(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f"Cannot replace differing staged file {path}.")
    else:
        with path.open("xb") as handle:
            handle.write(data)


def stage():
    files = json.loads((PARENT_STATE / "charter.approval.json").read_text(encoding="utf-8"))["fingerprints"]
    archive = (REFERENCE / "runs/input/fresh-d.npz").read_bytes()
    parent_manifest = (REFERENCE / "runs/input/manifest.json").read_bytes()
    if digest(archive) != files["source:runs/input/fresh-d.npz"] or digest(parent_manifest) != files["source:runs/input/manifest.json"]:
        raise ValueError("The archived dataset or manifest differs from experiment 11.")
    names = [row["id"] for row in json.loads(parent_manifest)["libraries"]]
    events = [json.loads(line) for line in (PARENT_STATE / "events.jsonl").read_text(encoding="utf-8").splitlines()]
    completed = [row for row in events if row["type"] == "completed"]
    if len(completed) != 12 or {row["step"] for row in completed} != set(range(1, 13)):
        raise ValueError("The archive does not have all 12 matched trajectories.")
    hashes = []
    histories = np.empty((8, 12, 59), dtype=int)
    with (np.load(io.BytesIO(archive), allow_pickle=False) as data,
          ZipFile(PARENT_STATE / "result.zip") as job_archive):
        for event in completed:
            step = PARENT_STATE / "steps" / f"{event['step']:04d}"
            raw = (step / "response.json").read_bytes()
            member = (step / "response.json").relative_to(REFERENCE).as_posix()
            if digest((step / "result.json").read_bytes()) != event["result_sha256"] or raw != job_archive.read(member):
                raise ValueError("Step result differs from the ledger or response differs from the Slurm archive.")
            response = json.loads(raw)
            start = response["start_id"]
            if start != event["step"] - 1 or [row["library"] for row in response["libraries"]] != names:
                raise ValueError("History metadata does not match the complete archive.")
            hashes.append({"start": start, "response_sha256": digest(raw)})
            for slot, block in enumerate(response["libraries"]):
                trace = block["trajectories"]["composition"]
                selected = [row["candidate"] for row in trace]
                if (len(selected) != 60 or len(set(selected)) != 60 or selected[:10] != data["starts"][slot, start].tolist()
                        or not all(type(i) is int and 0 <= i < 177 for i in selected)
                        or not np.array_equal(data["y"][slot, selected], [row["property"] for row in trace])):
                    raise ValueError("Candidate, property, or start does not match approved archive.")
                histories[slot, start] = selected[:59]
        output = io.BytesIO()
        np.savez_compressed(output, x2=data["x2"], xrd=data["xrd"], y=data["y"], histories=histories)
    staged = output.getvalue()
    metadata = {"source": PARENT_ID, "archive_sha256": digest(archive), "staged_sha256": digest(staged),
                "libraries": names, "verified_histories": 96, "archive_response_sha256": hashes}
    for filename in ("sd_policy.py", "sd_study.py"):
        content = (BENCHMARKS / "synthetic-d" / filename).read_bytes()
        if digest(content) != files[f"source:runs/input/worker/{filename}"]:
            raise ValueError(f"Reference policy differs: {filename}")
        stage_bytes(OUTPUT / "worker" / filename, content)
    stage_bytes(OUTPUT / "replay.npz", staged)
    stage_bytes(OUTPUT / "manifest.json", (json.dumps(metadata, indent=2) + "\n").encode())
    print("Verified 96 archived composition-only histories and the original PCA and composition-only predictors.")


if __name__ == "__main__":
    stage()
