"""Stage frozen policy sources and parity controls without copying experimental archives."""

import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
REFERENCE = ROOT.parent / "synthetic-d-transfer/sequential-tuned-structure"
STATE = REFERENCE / "runs/_campaigns/p4-synthetic-d-sequential-tuned-structure-v2"
ARCHIVE_HASH = "a84a83f33034a0a1275268ac86c6ba9f41ba20feb71825040780df800d512d14"
DATA_HASH = "0ff1898ee8b05ddfd8abf1bef2498af9a9b174d15aa82fbbbd735f0a189f99b7"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(relative, raw):
    path = INPUT / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        if path.read_bytes() != raw:
            raise ValueError(f"Staged input differs: {relative}.")
        return
    with path.open("xb") as handle:
        handle.write(raw)


def stage():
    approved = json.loads((STATE/"charter.approval.json").read_text())["fingerprints"]
    for name in ("sd_policy.py", "sd_study.py", "tuned_reference.py", "ei_reference.py"):
        relative = f"runs/input/worker/{name}"
        source = (REFERENCE/relative).read_bytes()
        if sha(source) != approved[f"source:{relative}"]:
            raise ValueError(f"Approved policy source differs: {name}.")
        write(f"worker/{name}", source)
    archive_path = STATE/"result.zip"
    if sha(archive_path.read_bytes()) != ARCHIVE_HASH:
        raise ValueError("Completed issue 26 archive differs.")
    with ZipFile(archive_path) as archive:
        dataset = archive.read((STATE.relative_to(REFERENCE)/"summary/fresh-d.npz").as_posix())
        raw = archive.read((STATE.relative_to(REFERENCE)/"steps/0001/response.json").as_posix())
    assert sha(dataset) == DATA_HASH
    old = json.loads(raw)
    assert old["start_id"] == 0 and len(old["libraries"]) == 8
    controls = [{arm: block["trajectories"][arm][10]["candidate"]
                 for arm in ("composition", "pca", "matern_mean")} for block in old["libraries"]]
    write("parity/fixture.npz", dataset)
    write("parity/choices.json", (json.dumps(controls)+"\n").encode())
    target = json.loads((STATE/"ssh-job.json").read_text())["target"]
    write("ssh-target.json", (json.dumps(target, indent=2)+"\n").encode())
    locator = {"relative_home_directory": "SNL Ag NP Optimization/Experimental Data npz files"}
    write("archive-locator.json", (json.dumps(locator, indent=2)+"\n").encode())
    print("Staged issue 26 parity checks and the existing archive locator.")


if __name__ == "__main__":
    stage()
