"""Stage the original PIMA histories, numerical workers and archived greedy controls."""

import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
REFERENCE = ROOT.parent / "pima-expected-improvement"
STATE = REFERENCE / "runs/_campaigns/p4-pima-expected-improvement-replay-v1"
FILES = (
    "manifest.json", "replay.npz", "greedy-controls.json",
    "worker/latent.py", "worker/sd_policy.py", "worker/sd_study.py",
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def stage():
    approval = json.loads((STATE / "charter.approval.json").read_text(encoding="utf-8"))
    target = json.loads((STATE / "ssh-job.json").read_text(encoding="utf-8"))["target"]
    files = {}
    for name in FILES:
        path = f"runs/input/{name}"
        data = (REFERENCE / path).read_bytes()
        if sha(data) != approval["fingerprints"][f"source:{path}"]:
            raise ValueError(f"The recorded EI replay bytes differ for {name}.")
        files[path] = data
    events = [json.loads(line) for line in (STATE / "events.jsonl").read_text(encoding="utf-8").splitlines()]
    completed = [row for row in events if row["type"] == "completed"]
    if len(completed) != 12:
        raise ValueError("Missing an EI archive start block.")
    checks = {}
    with ZipFile(STATE / "result.zip") as bundle:
        for event in completed:
            step = STATE / "steps" / f"{event['step']:04d}"
            path = step / "response.json"
            raw = path.read_bytes()
            if sha((step / "result.json").read_bytes()) != event["result_sha256"] or raw != bundle.read(path.relative_to(REFERENCE).as_posix()):
                raise ValueError(f"Archived EI response changed for step {event['step']}.")
            response = json.loads(raw)
            checks[str(response["start_id"])] = {
                lib["library"]: [
                    [{"candidate": selected, "arm": arm, "mean": row["predictions"][arm]["mean"],
                      "std": row["predictions"][arm]["std"]}
                     for arm, selected in sorted(row["choices"].items())]
                    for row in lib["checkpoints"]
                ] for lib in response["libraries"]
            }
    files["runs/input/posterior-controls.json"] = (json.dumps(checks, indent=2) + "\n").encode()
    files["runs/input/ssh-target.json"] = (json.dumps(target, indent=2) + "\n").encode()
    for relative, data in files.items():
        path = ROOT / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.is_file():
            if path.read_bytes() != data:
                raise ValueError(f"Already-staged data differs for {relative}.")
            continue
        with path.open("xb") as handle:
            handle.write(data)
    print("Staged the checksum-verified inputs and greedy controls from P4 issue 15.")


if __name__ == "__main__":
    stage()
