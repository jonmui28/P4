"""Stage the sealed issue 18 control metrics and archived prefixes."""

import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
REFERENCE = ROOT.parent / "pima-xrd-attribution"
STATE = REFERENCE / "runs/_campaigns/p4-pima-xrd-attribution-v1"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(relative, raw):
    path = ROOT / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        if path.read_bytes() != raw:
            raise ValueError(f"Existing staged file differs: {relative}")
    else:
        with path.open("xb") as f:
            f.write(raw)


def stage():
    approval = json.loads((STATE / "charter.approval.json").read_text())["fingerprints"]
    for relative in ("reference_model.py", "runs/input/replay.npz", "runs/input/manifest.json",
                     "runs/input/legacy-controls.json", "runs/input/worker/baseline_score.py"):
        raw = (REFERENCE / relative).read_bytes()
        if sha(raw) != approval[f"source:{relative}"]:
            raise ValueError(f"Historical source differs: {relative}")
        save(relative, raw)
    baseline = STATE / "summary/matched-prefixes.csv"
    raw = baseline.read_bytes()
    with ZipFile(STATE / "result.zip") as bundle:
        if raw != bundle.read(baseline.relative_to(REFERENCE).as_posix()):
            raise ValueError("Issue 18 metrics differ from the original remote bundle.")
    save("runs/input/attribution-metrics.csv", raw)
    profile = json.loads((STATE / "ssh-job.json").read_text())["target"]
    save("runs/input/ssh-target.json",(json.dumps(profile,indent=2)+"\n").encode())


if __name__ == "__main__":
    stage()
