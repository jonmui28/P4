"""Stage the approved policy sources and prior measured replay checks."""

from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

from settings import INITIAL


ROOT = Path(__file__).resolve().parent
PRIOR = ROOT.parent / "experimental-structure-replay"
PRIOR_STATE = "runs/_campaigns/p4-experimental-structure-replay-v1"
SHUFFLE = ROOT.parent / "synthetic-d-transfer/sequential-pairing"
SHUFFLE_STATE = "runs/_campaigns/p4-synthetic-d-sequential-pairing-v1"


def checked(path, expected):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError(f"Archived source or result checksum differs for {path}.")
    return raw


def stage(name, content):
    path = ROOT / "runs/input" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != content:
            raise ValueError(f"Existing replay input differs for {path.name}.")
        return
    with path.open("xb") as handle:
        handle.write(content)


def stage_json(name, content):
    stage(name, (json.dumps(content, indent=2) + "\n").encode())


def main():
    approval = checked(PRIOR / PRIOR_STATE / "charter.approval.json",
                       "7cfb4a95e0cd3c7470536d01dd3c48d34a23a2e3af1d1ea306b78abb418bc66c")
    pins = json.loads(approval)["fingerprints"]
    for name in ("archive-locator.json", "worker/sd_policy.py", "worker/sd_study.py"):
        relative = f"runs/input/{name}"
        stage(name, checked(PRIOR / relative, pins[f"source:{relative}"]))
    shuffle_approval = checked(SHUFFLE / SHUFFLE_STATE / "charter.approval.json",
                               "c9f0d903defb617acf3305bc8e16517387f8af0e0b7b1c3c0f63698fa25cd2dd")
    stage("worker/shuffle_reference.py", checked(SHUFFLE / "measurement.py", json.loads(shuffle_approval)["fingerprints"]["measurement"]))

    result = PRIOR / PRIOR_STATE / "result.zip"
    checked(result, "bca4a6555121b0e11309f40ad6e36430fa31ce274f6e5750562fb7d1fc270996")
    controls = []
    with ZipFile(result) as archive:
        for start in range(24):
            data = json.loads(archive.read(f"{PRIOR_STATE}/steps/{start + 1:04d}/response.json"))
            task = next(task for task in data["tasks"] if task["task"] == "nbvmno_gap")
            if data["start_id"] != start or len(task["initial"]) != INITIAL:
                raise ValueError("Unexpected start in measured P4 #27 archive.")
            controls.append({"start": start, "initial": task["initial"],
                             "choices": {arm: task["trajectories"][arm][INITIAL]["candidate"]
                                         for arm in ("composition", "pca")}})
    stage_json("reference-starts.json", controls)
    stage_json("ssh-target.json", json.loads((PRIOR / PRIOR_STATE / "ssh-job.json").read_text())["target"])
    print("Staged the P4 #27 policy and matched reference starts, and the P4 #11 shuffle implementation.")


if __name__ == "__main__":
    main()
