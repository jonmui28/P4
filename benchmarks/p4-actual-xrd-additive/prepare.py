"""Stage the exact P4 #28 histories, Synthetic D archive and policy sources."""

from hashlib import sha256
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent
PRIOR = ROOT.parent / "structure-error-mechanism"
STATE = PRIOR / "runs/_campaigns/p4-structure-error-mechanism-v1"


def main():
    approval = (STATE / "charter.approval.json").read_bytes()
    if sha256(approval).hexdigest() != "9d35252a00f781eefa9ec0cbbbc731c77930eb6a7493674dfddfec30b2591ee0":
        raise ValueError("P4 #28 approval checksum differs.")
    pins = json.loads(approval)["fingerprints"]
    loader = (ROOT / "data.py").read_bytes()
    if pins["source:data.py"] not in {sha256(loader).hexdigest(), sha256(loader.replace(b"\r\n", b"\n")).hexdigest()}:
        raise ValueError("Expected the #28 data loader.")
    for name in ("archive-locator.json", "synthetic.npz", "synthetic-manifest.json", "histories.json",
                 "worker/sd_policy.py", "worker/ei_reference.py", "worker/transfer_models.py", "worker/generate.py"):
        relative = f"runs/input/{name}"
        raw = (PRIOR / relative).read_bytes()
        if sha256(raw).hexdigest() != pins[f"source:{relative}"]:
            raise ValueError(f"P4 #28 fingerprint differs: {relative}")
        destination = ROOT / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists():
            if destination.read_bytes() != raw:
                raise ValueError(f"Existing replay input differs: {relative}")
        else:
            with destination.open("xb") as handle:
                handle.write(raw)
    target = json.loads((STATE / "ssh-job.json").read_text())["target"]
    (ROOT / "runs/input/ssh-target.json").write_text(json.dumps(target, indent=2) + "\n", encoding="utf-8")
    print("Verified and staged the P4 #28 archive and histories.")


if __name__ == "__main__":
    main()
