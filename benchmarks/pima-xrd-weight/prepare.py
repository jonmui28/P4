"""Stage exact archived inputs and control metrics for the one-weight experiment."""

import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
RESTORATION = ROOT.parent / "pima-historical-restoration"
ATTRIBUTION = ROOT.parent / "pima-xrd-attribution"
STATE = RESTORATION / "runs/_campaigns/p4-pima-historical-restoration-v1"
ATTRIBUTION_STATE = ATTRIBUTION / "runs/_campaigns/p4-pima-xrd-attribution-v1"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(relative, raw):
    path = ROOT / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        if path.read_bytes() != raw:
            raise ValueError(f"Existing input differs: {relative}")
        return
    with path.open("xb") as stream:
        stream.write(raw)


def imported_scores(root, state):
    path = state / "summary/matched-prefixes.csv"
    raw = path.read_bytes()
    with ZipFile(state / "result.zip") as archive:
        if archive.read(path.relative_to(root).as_posix()) != raw:
            raise ValueError("Imported scores differ from the original Locust archive.")
    return raw


def stage():
    approval = json.loads((STATE / "charter.approval.json").read_text())["fingerprints"]
    for name in ("reference_model.py", "runs/input/replay.npz", "runs/input/manifest.json",
                 "runs/input/legacy-controls.json", "runs/input/worker/baseline_score.py"):
        raw = (RESTORATION / name).read_bytes()
        if sha(raw) != approval[f"source:{name}"]:
            raise ValueError(f"Frozen restoration input differs: {name}")
        write(name,raw)
    write("runs/input/restoration-metrics.csv",imported_scores(RESTORATION,STATE))
    write("runs/input/attribution-metrics.csv",imported_scores(ATTRIBUTION,ATTRIBUTION_STATE))
    cards = json.loads((STATE / "summary/summary.json").read_text())["numerical_environment"]
    write("runs/input/historical-environment.json",(json.dumps(cards,indent=2,sort_keys=True)+"\n").encode())
    target = json.loads((STATE / "ssh-job.json").read_text())["target"]
    write("runs/input/ssh-target.json",(json.dumps(target,indent=2)+"\n").encode())
    print("Staged exact issue 17 and 18 inputs and control records.")


if __name__ == "__main__":
    stage()
