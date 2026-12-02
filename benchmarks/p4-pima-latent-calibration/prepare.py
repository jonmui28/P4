"""Pin the restored PIMA reference and two disjoint archived Synthetic D cohorts."""

from hashlib import sha256
import io
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
RESTORED = ROOT.parent / "pima-historical-restoration"
TUNED = ROOT.parent / "synthetic-d-transfer/sequential-tuned-structure"
RESTORE_STATE = "runs/_campaigns/p4-pima-historical-restoration-v1"
TUNED_STATE = "runs/_campaigns/p4-synthetic-d-sequential-tuned-structure-v2"
TUNED_SHA = "a84a83f33034a0a1275268ac86c6ba9f41ba20feb71825040780df800d512d14"


def digest(raw):
    return sha256(raw).hexdigest()


def stage(path, raw):
    output = ROOT / path
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists() and output.read_bytes() != raw:
        raise ValueError(f"Existing input differs: {path}")
    if not output.exists():
        output.write_bytes(raw)


def main():
    restored_state = RESTORED / RESTORE_STATE
    tuned_state = TUNED / TUNED_STATE
    approved = json.loads((restored_state / "charter.approval.json").read_bytes())["fingerprints"]
    for name in ("reference_model.py", "runs/input/replay.npz", "runs/input/manifest.json",
                 "runs/input/legacy-controls.json"):
        raw = (RESTORED / name).read_bytes()
        if digest(raw) != approved[f"source:{name}"]:
            raise ValueError(f"Frozen #17 input differs: {name}")
        stage(name, raw)

    tuned_archive = tuned_state / "result.zip"
    if digest(tuned_archive.read_bytes()) != TUNED_SHA:
        raise ValueError("The #26 result differs from its frozen archive.")
    reference, histories = [], []
    with ZipFile(restored_state / "result.zip") as old, ZipFile(tuned_archive) as fresh:
        fixture = fresh.read(f"{TUNED_STATE}/summary/fresh-d.npz")
        manifest = json.loads(fresh.read(f"{TUNED_STATE}/summary/library-manifest.json"))
        if digest(fixture) != manifest["dataset_sha256"]:
            raise ValueError("The #26 fixture digest changed.")
        names = [lib["id"] for lib in manifest["libraries"]]
        for start in range(12):
            path = f"steps/{start + 1:04d}/response.json"
            restored = json.loads(old.read(f"{RESTORE_STATE}/{path}"))
            tuned = json.loads(fresh.read(f"{TUNED_STATE}/{path}"))
            if restored["start_id"] != start or tuned["start_id"] != start:
                raise ValueError("Archived starts are out of order.")
            if [item["library"] for item in tuned["libraries"]] != names:
                raise ValueError("Archived #26 library order differs.")
            reference.append({
                item["library"]: {
                    str(row["checkpoint"]): {key: row[key] for key in ("eligible", "ei_choice", "mean", "std")}
                    for row in item["checkpoints"] if row["checkpoint"] in (10, 20)
                } for item in restored["libraries"]
            })
            histories.append([
                [row["candidate"] for row in item["trajectories"]["composition"][:20]]
                for item in tuned["libraries"]
            ])
    history = np.asarray(histories).transpose(1, 0, 2)
    old_names = json.loads((INPUT / "manifest.json").read_bytes())["libraries"]
    with np.load(io.BytesIO(fixture), allow_pickle=False) as new, np.load(INPUT / "replay.npz", allow_pickle=False) as old:
        if (len(names) != 8 or history.shape != (8, 12, 20)
                or not np.array_equal(history[:, :, :10], new["starts"])
                or not np.array_equal(new["x2"], old["x2"])):
            raise ValueError("The comparison needs matched starts and the same composition grid.")
        if any(np.array_equal(a, b) for a in new["y"] for b in old["y"]):
            raise ValueError("Calibration and evaluation reuse a library.")
        stages = io.BytesIO()
        np.savez_compressed(stages, x2=new["x2"], xrd=new["xrd"], y=new["y"], histories=history)
        row_manifest = {}
        for cohort, labels, schedules in (("development", old_names, old["histories"]), ("validation", names, history)):
            row_manifest[cohort] = {
                name: [{
                    str(count): {"observed": schedule[:count].tolist(),
                                 "heldout": np.setdiff1d(np.arange(len(old["x2"])), schedule[:count]).tolist()}
                    for count in (10, 20)
                } for schedule in schedules[index]]
                for index, name in enumerate(labels)
            }
    stage("runs/input/validation.npz", stages.getvalue())
    stage("runs/input/replay-rows.json", json.dumps(row_manifest, sort_keys=True).encode())
    stage("runs/input/validation-manifest.json", json.dumps(manifest, sort_keys=True).encode())
    stage("runs/input/reference-choices.json", json.dumps(reference, sort_keys=True).encode())
    target = json.loads((restored_state / "ssh-job.json").read_bytes())["target"]
    stage("runs/input/ssh-target.json", json.dumps(target, sort_keys=True).encode())
    print("Pinned #17 prefixes and #26 fixtures, 192 forecast sets per cohort.")


if __name__ == "__main__":
    main()
