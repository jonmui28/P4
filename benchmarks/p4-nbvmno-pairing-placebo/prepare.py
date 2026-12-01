"""Stage the archived #32 start schedule, baseline outcomes and approved policy."""

from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
PRIOR = ROOT.parent / "p4-nbvmno-sequential-pairing"
STATE = "runs/_campaigns/p4-nbvmno-sequential-pairing-v1"


def checked(path, expected):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError(f"P4 #32 checksum differs for {path.name}.")
    return raw


def stage(name, content):
    path = ROOT / "runs/input" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != content:
            raise ValueError(f"Existing replay input differs: {name}.")
        return
    with path.open("xb") as handle:
        handle.write(content)


def stage_json(name, data):
    stage(name, (json.dumps(data, indent=2) + "\n").encode())


def main():
    approval = checked(PRIOR / STATE / "charter.approval.json",
                       "55eefc841df0851ee790486a0d43e332fd56a691f26c0c93631947e2b4e269e0")
    pins = json.loads(approval)["fingerprints"]
    for name in ("archive-locator.json", "worker/sd_policy.py"):
        relative = f"runs/input/{name}"
        stage(name, checked(PRIOR / relative, pins[f"source:{relative}"]))
    result = PRIOR / STATE / "result.zip"
    checked(result, "8e7d73cfcf434e2cb222e8e5707ba6fb64ad679516882f1cfcb6c5847de36e8a")
    with ZipFile(result) as archive:
        for name in ("matched-starts.csv", "start-schedule.json"):
            stage(name, archive.read(f"{STATE}/summary/{name}"))
        step = json.loads(archive.read(f"{STATE}/steps/0001/response.json"))
        first = step["blocks"][0]
        if step["batch"] != 0 or first["start"] != 0:
            raise ValueError("P4 #32 original shuffle parity record is missing.")
        stage_json("shuffle-parity.json", first["trajectories"]["shuffled_pca"])
    stage_json("ssh-target.json", json.loads((PRIOR / STATE / "ssh-job.json").read_text())["target"])
    print("Staged P4 #32’s exact 48 starts, baseline scores and original shuffle verification trace.")


if __name__ == "__main__":
    main()
