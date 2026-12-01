"""Stage the approved P4 #28 inputs and the reference decisions."""

from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parent
PRIOR = ROOT.parent / "structure-error-mechanism"
PRIOR_ID = "p4-structure-error-mechanism-v1"
STATE = f"runs/_campaigns/{PRIOR_ID}"
RESULT_HASH = "0ca20052f81ade1cb698410a9336843d71515d649ea7a5101efd99a1e6b249d1"
APPROVAL_HASH = "9d35252a00f781eefa9ec0cbbbc731c77930eb6a7493674dfddfec30b2591ee0"


def canonical(raw):
    """Git text checkout can replace LF with CRLF without changing the source."""
    return raw.replace(b"\r\n", b"\n")


def write(relative, raw):
    path = ROOT / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError(f"Existing replay input differs: {relative}")
    else:
        with path.open("xb") as handle:
            handle.write(raw)


def stage():
    archive_path = PRIOR / STATE / "result.zip"
    approval = (PRIOR / STATE / "charter.approval.json").read_bytes()
    if sha256(archive_path.read_bytes()).hexdigest() != RESULT_HASH:
        raise ValueError("P4 #28 result archive checksum differs.")
    if sha256(approval).hexdigest() != APPROVAL_HASH:
        raise ValueError("P4 #28 approval checksum differs.")
    pins = json.loads(approval)["fingerprints"]
    for key, fingerprint in pins.items():
        if key.startswith("source:runs/input/"):
            relative = key.removeprefix("source:")
            raw = (PRIOR / relative).read_bytes()
            if sha256(raw).hexdigest() != fingerprint:
                raise ValueError(f"P4 #28 fingerprint differs: {relative}")
            write(relative, raw)
    for name, key in (("measurement.py", "measurement"), ("phase_diagnostics.py", "source:phase_diagnostics.py")):
        raw = (PRIOR / name).read_bytes()
        if sha256(raw).hexdigest() != pins[key]:
            raw = canonical(raw)
        if sha256(raw).hexdigest() != pins[key]:
            raise ValueError(f"P4 #28 source fingerprint differs: {name}")
        destination = "prior_fit.py" if name == "measurement.py" else name
        write(f"runs/input/worker/{destination}", raw)
    raw = (ROOT / "data.py").read_bytes()
    if pins["source:data.py"] not in {sha256(raw).hexdigest(), sha256(canonical(raw)).hexdigest()}:
        raise ValueError("The data loader must match P4 #28.")
    with ZipFile(archive_path) as archive:
        for dataset in ("nbvmno", "synthetic"):
            filename = f"{dataset}-prefixes.csv"
            write(f"runs/input/{filename}", archive.read(f"{STATE}/summary/{filename}"))
    target = json.loads((PRIOR / STATE / "ssh-job.json").read_text())["target"]
    write("runs/input/ssh-target.json", (json.dumps(target, indent=2) + "\n").encode())
    print("Staged the pinned P4 #28 source, observations, and decision reference.")


if __name__ == "__main__":
    stage()
