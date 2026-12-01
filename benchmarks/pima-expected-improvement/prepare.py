"""Stage the exact inputs, implementations, and greedy controls from P4 issue 12."""

import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
REFERENCE = ROOT.parent / "pima-shared-latent"
STATE = REFERENCE / "runs/_campaigns/p4-pima-shared-latent-replay-v1"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_once(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f"Staged bytes differ for {path.name}.")
        return
    with path.open("xb") as handle:
        handle.write(data)


def stage():
    approval = json.loads((STATE / "charter.approval.json").read_text(encoding="utf-8"))["fingerprints"]
    for path in ("latent.py", "runs/input/replay.npz", "runs/input/manifest.json",
                 "runs/input/worker/sd_policy.py", "runs/input/worker/sd_study.py"):
        raw = (REFERENCE / path).read_bytes()
        if digest(raw) != approval[f"source:{path}"]:
            raise ValueError(f"Frozen input differs for {path}.")
        target = "runs/input/worker/latent.py" if path == "latent.py" else path
        write_once(ROOT / target, raw)
    events = [json.loads(line) for line in (STATE / "events.jsonl").read_text(encoding="utf-8").splitlines()]
    completed = sorted((row for row in events if row["type"] == "completed"), key=lambda row: row["step"])
    if [row["step"] for row in completed] != list(range(1, 13)):
        raise ValueError("The source campaign is missing one or more completed starts.")
    controls = {}
    with ZipFile(STATE / "result.zip") as archive:
        for row in completed:
            step = STATE / "steps" / f"{row['step']:04d}"
            response_path = step / "response.json"
            raw = response_path.read_bytes()
            if (digest((step / "result.json").read_bytes()) != row["result_sha256"]
                    or raw != archive.read(response_path.relative_to(REFERENCE).as_posix())):
                raise ValueError(f"Archived start {row['step']} differs from its original result.")
            response = json.loads(raw)
            controls[str(response["start_id"])] = {
                lib["library"]: [[r["choices"][arm] for arm in ("paired_latent", "masked_latent", "pca")]
                                 for r in lib["checkpoints"]]
                for lib in response["libraries"]
            }
    write_once(ROOT / "runs/input/greedy-controls.json", (json.dumps(controls, indent=2) + "\n").encode())
    profile = json.loads((STATE / "ssh-job.json").read_text(encoding="utf-8"))["target"]
    write_once(ROOT / "runs/input/ssh-target.json", (json.dumps(profile, indent=2) + "\n").encode())
    print("Staged exact P4 issue 12 inputs, source, and 1,440 greedy controls.")


if __name__ == "__main__":
    stage()
