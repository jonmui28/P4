"""Read and verify the approved P4 transfer archive."""
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from research_factory import generic_campaign as campaign

TRANSFER = Path(__file__).resolve().parent.parent


def source(split):
    root = TRANSFER / split
    suffix = "development-v2" if split == "development" else "holdback-v2"
    charter_id = f"p4-synthetic-d-transfer-{suffix}"
    charter_path = root / "campaigns" / f"{charter_id}.json"
    charter = campaign.load_charter(charter_path, root)
    approval = campaign._approval(charter_path, root, charter)
    state = campaign._state(root, charter)
    events = campaign._events(root, charter)
    completed = [event for event in events if event["type"] == "completed"]
    verified = campaign._history(root, charter, events)
    if len(completed) != 12 or len(verified) != 12:
        raise ValueError(f"{split} does not contain the entire approved archive.")
    meta = json.loads((root / "runs/input/manifest.json").read_text(encoding="utf-8"))
    return root, state, completed, verified, approval, meta


def verified_responses(split):
    root, state, completed, verified, approval, meta = source(split)
    with ZipFile(state / "result.zip") as archive:
        for start, (event, row) in enumerate(zip(completed, verified, strict=True)):
            path = state / "steps" / f"{event['step']:04d}" / "response.json"
            raw = path.read_bytes()
            if archive.read(path.relative_to(root).as_posix()) != raw:
                raise ValueError(f"Response differs from the imported worker archive in {split}, start {start}.")
            response = json.loads(raw)
            ids = [entry["id"] for entry in meta["libraries"]]
            if (response["start_id"] != start or response["observations"] != row["observations"]
                    or [value["library"] for value in response["libraries"]] != ids
                    or len(response["libraries"]) != 4):
                raise ValueError(f"P4 workspace block is inconsistent in {split}, start {start}.")
            yield start, response, {"split": split, "parent_charter_sha256": approval["charter_sha256"],
                                    "response_sha256": hashlib.sha256(raw).hexdigest(),
                                    "mlflow_run_id": event["mlflow_run_id"]}


def write_json(path, value):
    encoded = (json.dumps(value, indent=2, allow_nan=False) + "\n").encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != encoded:
            raise ValueError(f"Pinned input differs: {path.name}")
        return
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes(encoded)
    temporary.replace(path)
