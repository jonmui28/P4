"""Stage exact restored forecasts and PCA scores from matched issue 17 records."""

import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
REFERENCE = ROOT.parent / "pima-historical-restoration"
STATE = REFERENCE / "runs/_campaigns/p4-pima-historical-restoration-v1"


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
    events = [json.loads(line) for line in (STATE / "events.jsonl").read_text().splitlines()]
    completed = [e for e in events if e["type"] == "completed"]
    expected = {}
    with ZipFile(STATE / "result.zip") as bundle:
        for event in completed:
            step = STATE / "steps" / f"{event['step']:04d}"
            response = step / "response.json"
            raw = response.read_bytes()
            if raw != bundle.read(response.relative_to(REFERENCE).as_posix()) or sha((step/"result.json").read_bytes()) != event["result_sha256"]:
                raise ValueError("Restoration archive and ledger disagree.")
            data = json.loads(raw)
            expected[str(data["start_id"])] = {
                lib["library"]: [
                    {key: row[key] for key in ("checkpoint","eligible","mean","std","greedy_choice","ei_choice")}
                    for row in lib["checkpoints"] if row["checkpoint"] in (10,20)
                ] for lib in data["libraries"]
            }
        baseline = STATE / "summary/matched-prefixes.csv"
        raw = baseline.read_bytes()
        if raw != bundle.read(baseline.relative_to(REFERENCE).as_posix()):
            raise ValueError("Issue 17 scoring table differs from its Locust archive.")
    if len(expected)!=12 or any(len(cells)!=8 or any(len(a)!=2 for a in cells.values()) for cells in expected.values()):
        raise ValueError("The paired reference lacks early matched forecasts.")
    save("runs/input/paired.json",(json.dumps(expected)+"\n").encode())
    save("runs/input/restoration-metrics.csv",raw)
    profile = json.loads((STATE / "ssh-job.json").read_text())["target"]
    save("runs/input/ssh-target.json",(json.dumps(profile,indent=2)+"\n").encode())


if __name__ == "__main__":
    stage()
