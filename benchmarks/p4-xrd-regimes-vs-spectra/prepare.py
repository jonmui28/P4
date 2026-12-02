"""Stage the approved measured history and trajectory controls from P4 #35 and #32."""

from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parent
FORECAST = ROOT.parent / "p4-masked-xrd-forecast"
FORECAST_STATE = "runs/_campaigns/p4-masked-xrd-forecast-v1"
SEQUENTIAL = ROOT.parent / "p4-nbvmno-sequential-pairing"
SEQUENTIAL_STATE = "runs/_campaigns/p4-nbvmno-sequential-pairing-v1"


def checked(path, expected):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError(f"Archived P4 fingerprint differs: {path.name}")
    return raw


def stage(name, raw):
    destination = ROOT / "runs/input" / name
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        if destination.read_bytes() != raw:
            raise ValueError(f"Existing staged input differs: {name}")
        return
    with destination.open("xb") as handle:
        handle.write(raw)


def main():
    approved = checked(FORECAST / FORECAST_STATE / "charter.approval.json",
                       "f2fc7ce2cc3751937be2b1fadc5965dcbd9c48bb23b6769aab86c38128c053b0")
    pins = json.loads(approved)["fingerprints"]
    source = (ROOT / "forecast_reference.py").read_bytes()
    if pins["measurement"] not in {sha256(source).hexdigest(), sha256(source.replace(b"\r\n", b"\n")).hexdigest()}:
        raise ValueError("Expected the archived #35 implementation.")
    for name in ("archive-locator.json", "sealed-fits.json", "worker/sd_policy.py", "worker/ei_reference.py"):
        relative = f"runs/input/{name}"
        stage(name, checked(FORECAST / relative, pins[f"source:{relative}"]))
    result = FORECAST / FORECAST_STATE / "result.zip"
    checked(result, "b2c5c8732d83513310d57cc3a34e2912abe97c0168a446c7e484a5ce6749d91c")
    with ZipFile(result) as archive:
        stage("fixed-reference.csv", archive.read(f"{FORECAST_STATE}/summary/nbvmno-prefixes.csv"))
    result = SEQUENTIAL / SEQUENTIAL_STATE / "result.zip"
    checked(result, "8e7d73cfcf434e2cb222e8e5707ba6fb64ad679516882f1cfcb6c5847de36e8a")
    with ZipFile(result) as archive:
        stage("start-schedule.json", archive.read(f"{SEQUENTIAL_STATE}/summary/start-schedule.json"))
        stage("sequential-reference.csv", archive.read(f"{SEQUENTIAL_STATE}/summary/matched-starts.csv"))
    target = json.loads((FORECAST / FORECAST_STATE / "ssh-job.json").read_text())["target"]
    stage("ssh-target.json", (json.dumps(target, indent=2) + "\n").encode())
    print("Staged the 48 frozen #35 histories and 48 #32 sequential starts.")


if __name__ == "__main__":
    main()
