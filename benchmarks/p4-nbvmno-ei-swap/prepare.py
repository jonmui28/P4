"""Stage the saved Nb–V–Mn–O GP fits and reference scores from experiment #29."""

from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parent
PRIOR = ROOT.parent / "p4-property-block-scales"
STATE = "runs/_campaigns/p4-property-block-scales-v1"
RESULT_HASH = "29d72abdb65987a3bc97d8eaf2bee49b3d2d2a85df574afe4ccdb45d44db6cdb"
APPROVAL_HASH = "ba679b9c81735bb23c6cb52bbdecf402a29f4d81e75eaa3216bf5197513f9f38"


def checked(path, expected):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError(f"P4 #29 checksum differs for {path.name}.")
    return raw


def stage(relative, content):
    path = ROOT / relative
    path.parent.mkdir(exist_ok=True, parents=True)
    if path.exists():
        if path.read_bytes() != content:
            raise ValueError(f"Existing staged input differs for {relative}.")
        return
    with path.open("xb") as handle:
        handle.write(content)


def main():
    result = PRIOR / STATE / "result.zip"
    checked(result, RESULT_HASH)
    pins = json.loads(checked(PRIOR / STATE / "charter.approval.json", APPROVAL_HASH))["fingerprints"]
    sources = ("archive-locator.json", "worker/sd_policy.py", "worker/ei_reference.py")
    for name in sources:
        relative = f"runs/input/{name}"
        stage(relative, checked(PRIOR / relative, pins[f"source:{relative}"]))

    prefixes = []
    with ZipFile(result) as archive:
        for start in range(24):
            record = json.loads(archive.read(f"{STATE}/steps/{start + 1:04d}/response.json"))
            blocks = record["libraries"]["nbvmno_gap"]
            if record["start_id"] != start or [len(b["history"]) for b in blocks] != [10, 20]:
                raise ValueError("P4 #29 archived start or checkpoint differs.")
            for block in blocks:
                saved = {key: block[key] for key in ("history", "eligible", "composition", "incumbent", "pca",
                                                     "pca_location", "pca_scale", "ratio")}
                saved["models"] = {key: block["models"][key] for key in ("shared", "separate")}
                prefixes.append({"start": start, **saved})
        stage("runs/input/nbvmno-prefixes.csv", archive.read(f"{STATE}/summary/nbvmno-prefixes.csv"))
    stage("runs/input/sealed-prefixes.json", (json.dumps(prefixes, allow_nan=False) + "\n").encode())
    target = json.loads((PRIOR / STATE / "ssh-job.json").read_text())["target"]
    stage("runs/input/ssh-target.json", (json.dumps(target, indent=2) + "\n").encode())
    print(f"Staged {len(prefixes)} saved measured prefixes. No model fits required.")


if __name__ == "__main__":
    main()
