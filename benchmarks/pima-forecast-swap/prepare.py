"""Stage matched property forecasts from the two verified Locust archives."""

import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
REFERENCES = {
    "15": ("pima-historical-restoration", "p4-pima-historical-restoration-v1",
           "be832bbb40b4304c858b813f9db496f63d7f690d5f34bc22822556c70765388e"),
    "30": ("pima-xrd-weight", "p4-pima-xrd-weight-v1",
           "fafb0c0ea275113a6a719013761d0347fc186eb2ff0f113e6995914f4187d436"),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def stage_file(name, raw):
    path = ROOT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        if path.read_bytes() != raw:
            raise ValueError(f"Existing staged input differs: {name}.")
        return
    with path.open("xb") as handle:
        handle.write(raw)


def verified_responses(root, state, expected_hash):
    events = [json.loads(line) for line in (state / "events.jsonl").read_text().splitlines()]
    finished = [event for event in events if event["type"] == "completed"]
    if {event["step"] for event in finished} != set(range(1, 13)) or len(finished) != 12:
        raise ValueError("Expected twelve completed blocks in each original replay.")
    path = state / "result.zip"
    if sha(path.read_bytes()) != expected_hash:
        raise ValueError("Original Locust archive checksum differs.")
    with ZipFile(path) as archive:
        for event in finished:
            step = state / "steps" / f"{event['step']:04d}"
            path = step / "response.json"
            raw = archive.read(path.relative_to(root).as_posix())
            if raw != path.read_bytes() or sha((step / "result.json").read_bytes()) != event["result_sha256"]:
                raise ValueError("Original forecast or result differs from the verified archive.")
            yield json.loads(raw)


def stage():
    forecasts = {}
    for arm, (directory, campaign_id, archive_hash) in REFERENCES.items():
        root = ROOT.parent / directory
        state = root / "runs/_campaigns" / campaign_id
        fingerprints = json.loads((state / "charter.approval.json").read_text())["fingerprints"]
        for name in ("runs/input/replay.npz", "runs/input/manifest.json"):
            raw = (root / name).read_bytes()
            if sha(raw) != fingerprints[f"source:{name}"]:
                raise ValueError(f"Original replay input differs: {name}.")
            stage_file(name, raw)
        for response in verified_responses(root, state, archive_hash):
            libraries = forecasts.setdefault(str(response["start_id"]), {})
            for library in response["libraries"]:
                rows = libraries.setdefault(library["library"], {})
                for row in library["checkpoints"]:
                    if row["checkpoint"] not in (10, 20):
                        continue
                    matched = rows.setdefault(str(row["checkpoint"]), {})
                    if arm in matched:
                        raise ValueError("Duplicate original forecast set.")
                    matched[arm] = {key: row[key] for key in ("eligible", "mean", "std", "ei_choice")}
        if arm == "30":
            target = json.loads((state / "ssh-job.json").read_text())["target"]
            stage_file("runs/input/ssh-target.json", (json.dumps(target, indent=2) + "\n").encode())
    if set(forecasts) != {str(slot) for slot in range(12)} or any(
        len(block) != 8 or any(set(rows) != {"10", "20"} or any(set(row) != {"15", "30"}
            for row in rows.values()) for rows in block.values()) for block in forecasts.values()
    ):
        raise ValueError("Expected 192 fully matched forecast sets.")
    raw = json.dumps(forecasts, allow_nan=False, separators=(",", ":")) + "\n"
    stage_file("runs/input/forecasts.json", raw.encode())
    print("Staged 192 matched forecasts from the verified P4 archives.")


if __name__ == "__main__":
    stage()
