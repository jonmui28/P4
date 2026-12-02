"""Pin the #26 fixtures, archived controls, and numerical dependencies."""

from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
SOURCE = ROOT.parent / "synthetic-d-transfer/sequential-tuned-structure"
STATE = "runs/_campaigns/p4-synthetic-d-sequential-tuned-structure-v2"
ARCHIVE_SHA = "a84a83f33034a0a1275268ac86c6ba9f41ba20feb71825040780df800d512d14"
WORKER_FILES = ("sd_policy.py", "tuned_reference.py", "ei_reference.py", "generate.py", "transfer_models.py")


def stage(name, content):
    path = INPUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != content:
            raise ValueError(f"Existing staged input differs: {name}")
    else:
        path.write_bytes(content)


def main():
    state = SOURCE / STATE
    archive_path = state / "result.zip"
    if sha256(archive_path.read_bytes()).hexdigest() != ARCHIVE_SHA:
        raise ValueError("The archived #26 result has changed.")
    pins = json.loads((state / "charter.approval.json").read_bytes())["fingerprints"]
    for name in WORKER_FILES:
        relative = f"runs/input/worker/{name}"
        content = (SOURCE / relative).read_bytes()
        if sha256(content).hexdigest() != pins[f"source:{relative}"]:
            raise ValueError(f"Frozen #26 numerical source differs: {name}")
        stage(f"worker/{name}", content)

    with ZipFile(archive_path) as archive:
        fixture = archive.read(f"{STATE}/summary/fresh-d.npz")
        manifest = archive.read(f"{STATE}/summary/library-manifest.json")
        if sha256(fixture).hexdigest() != json.loads(manifest)["dataset_sha256"]:
            raise ValueError("The #26 fixture differs from its manifest.")
        stage("fixture.npz", fixture)
        stage("library-manifest.json", manifest)
        controls = []
        for start in range(12):
            block = json.loads(archive.read(f"{STATE}/steps/{start + 1:04d}/response.json"))
            if block["start_id"] != start:
                raise ValueError("Unexpected #26 replay block order.")
            controls.append([
                {"library": lib["library"], "initial": lib["initial"], **{
                    arm: [row["candidate"] for row in lib["trajectories"][arm][:20]]
                    for arm in ("composition", "matern_mean")
                }} for lib in block["libraries"]
            ])
    stage("controls.json", (json.dumps({"archive_sha256": ARCHIVE_SHA, "blocks": controls}, indent=2) + "\n").encode())
    target = json.loads((state / "ssh-job.json").read_bytes())["target"]
    target["minutes"] = 10
    stage("ssh-target.json", (json.dumps(target, indent=2) + "\n").encode())
    print("Pinned all 96 matched #26 starts and both archived trajectories through measurement 20.")


if __name__ == "__main__":
    main()
