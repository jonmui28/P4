"""Stage the sealed P4 #34 measured fits and reference results."""

from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parent
PRIOR = ROOT.parent / "p4-actual-xrd-additive"
STATE = "runs/_campaigns/p4-actual-xrd-additive-v1"


def checked(path, expected):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError(f"P4 #34 checksum differs for {path.name}.")
    return raw


def stage(name, raw):
    path = ROOT / "runs/input" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError(f"Existing replay input differs: {name}")
        return
    with path.open("xb") as handle:
        handle.write(raw)


def main():
    approval = checked(PRIOR / STATE / "charter.approval.json",
                       "4a05172c6ed6185212cbe3bb8f7d2b2fdbb59ace7304127c93ac99e9a4319b7f")
    pins = json.loads(approval)["fingerprints"]
    for name in ("archive-locator.json", "worker/sd_policy.py", "worker/ei_reference.py"):
        relative = f"runs/input/{name}"
        stage(name, checked(PRIOR / relative, pins[f"source:{relative}"]))
    result = PRIOR / STATE / "result.zip"
    checked(result, "bfc54aa456254600e8c3e08bc8fa0f5cd7e65f46d89ea2dbeb4dbcf0d9d2ac3e")
    with ZipFile(result) as archive:
        measured = []
        for step in range(1, 9):
            block = json.loads(archive.read(f"{STATE}/steps/{step:04d}/response.json"))
            measured.extend(row for row in block["blocks"] if row["library"] == "nbvmno_gap" and row["condition"] == "measured")
        if sorted((row["start"], len(row["history"])) for row in measured) != [(start, n) for start in range(24) for n in (10, 20)]:
            raise ValueError("Expected exactly the 48 measured prefixes from #34.")
        stage("sealed-fits.json", (json.dumps(measured, allow_nan=False) + "\n").encode())
        stage("reference.csv", archive.read(f"{STATE}/summary/measured-prefixes.csv"))
    target = json.loads((PRIOR / STATE / "ssh-job.json").read_text())["target"]
    stage("ssh-target.json", (json.dumps(target, indent=2) + "\n").encode())
    print("Verified and staged 48 measured fits from P4 #34.")


if __name__ == "__main__":
    main()
