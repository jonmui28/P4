"""Freeze the matched AUCs from the imported and scored development responses."""
import hashlib
import json
import math
from pathlib import Path
from statistics import mean
from zipfile import ZipFile

from research_factory import generic_campaign as campaign

ROOT = Path(__file__).resolve().parent
PARENT = ROOT.parent / "development"
PARENT_ID = "p4-synthetic-d-transfer-development-v2"
SOURCE = PARENT / "campaigns" / f"{PARENT_ID}.json"
DESTINATION = ROOT / "runs/input/archived-regret.json"
ARMS = ("composition", "pca", "nmf")


def prepare():
    charter = campaign.load_charter(SOURCE, PARENT)
    approval = campaign._approval(SOURCE, PARENT, charter)
    state = campaign._state(PARENT, charter)
    events = campaign._events(PARENT, charter)
    ledger = [event for event in events if event["type"] == "completed"]
    verified = campaign._history(PARENT, charter, events)
    meta_path = PARENT / "runs/input/manifest.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if campaign.campaign_status(SOURCE, PARENT)["status"] != "complete" or len(verified) != 12:
        raise ValueError("Replay needs the full pinned development archive.")
    data = []
    with ZipFile(state / "result.zip") as imported:
        for start, (event, metric) in enumerate(zip(ledger, verified, strict=True)):
            path = state / "steps" / f"{event['step']:04d}" / "response.json"
            raw = path.read_bytes()
            if imported.read(path.relative_to(PARENT).as_posix()) != raw:
                raise ValueError(f"Run {start} differs from the imported result archive.")
            response = json.loads(raw)
            if response["start_id"] != start or response["observations"] != metric["observations"]:
                raise ValueError(f"Run {start} has mismatched metrics or identifiers.")
            cases = {}
            common_start = None
            for lib, block in zip(meta["libraries"], response["libraries"], strict=True):
                if lib["id"] != block["library"] or block["start_id"] != start:
                    raise ValueError("Unexpected library or start in the archived response.")
                initial = block["initial"]
                if common_start is None:
                    common_start = initial
                if initial != common_start or len(initial) != 10:
                    raise ValueError("Library initials differ within the matched start.")
                seen = {}
                for trajectory in block["trajectories"]:
                    rows = trajectory["rows"]
                    if len(rows) != 60 or [row["candidate"] for row in rows[:10]] != initial:
                        raise ValueError("Archived trajectory is missing its shared initial observations.")
                    auc = mean(row["regret"] for row in rows[10:])
                    if not math.isclose(auc, trajectory["statistics"]["auc"], abs_tol=1e-12):
                        raise ValueError("Archived mean regret differs from the trajectory.")
                    for seed in trajectory["model_seeds"]:
                        key = (trajectory["arm"], seed)
                        if key in seen:
                            raise ValueError("Duplicate arm and model seed.")
                        seen[key] = auc
                if seen.keys() != {(arm, seed) for arm in ARMS for seed in (100, 101)}:
                    raise ValueError("Archived trajectory list is incomplete.")
                cases[f"m{lib['phase_index']}_p{lib['property_index']}"] = {
                    arm: mean(seen[arm, seed] for seed in (100, 101)) for arm in ARMS}
            if set(cases) != {"m1_p1", "m1_p2", "m2_p1", "m2_p2"}:
                raise ValueError("Crossed library design is incomplete.")
            data.append({"start": start, "cells": cases, "mlflow_run_id": event["mlflow_run_id"],
                         "response_sha256": hashlib.sha256(raw).hexdigest()})
    bundle = {"parent": PARENT_ID, "parent_charter_sha256": approval["charter_sha256"], "starts": data}
    encoded = (json.dumps(bundle, indent=2, allow_nan=False) + "\n").encode("utf-8")
    DESTINATION.parent.mkdir(parents=True, exist_ok=True)
    if DESTINATION.exists():
        if DESTINATION.read_bytes() != encoded:
            raise ValueError("An existing staged replay input differs.")
    else:
        with DESTINATION.open("xb") as handle:
            handle.write(encoded)
    print("Verified 12 matched starts and recomputed the archived AUCs.")


if __name__ == "__main__":
    prepare()
