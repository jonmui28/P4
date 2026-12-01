"""Validate the archived candidate-level forecasts and stage only the 20-point prefixes."""

import ast
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
BENCHMARKS = ROOT.parent
REFERENCES = {
    "pima": ("pima-historical-restoration","p4-pima-historical-restoration-v1"),
    "pca": ("pima-cross-modal-holdout","p4-pima-cross-modal-holdout-v1"),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(relative, raw):
    destination = ROOT / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.is_file():
        if destination.read_bytes() != raw:
            raise ValueError(f"Existing staged input differs for {relative}.")
    else:
        with destination.open("xb") as file:
            file.write(raw)


def verified_sources(root, state):
    events = [json.loads(line) for line in (state/"events.jsonl").read_text().splitlines()]
    finished = [event for event in events if event["type"]=="completed"]
    if {event["step"] for event in finished} != set(range(1,13)) or len(finished)!=12:
        raise ValueError("Archive does not have all twelve original blocks.")
    with ZipFile(state/"result.zip") as original:
        for event in finished:
            step = state/"steps"/f"{event['step']:04d}"
            path = step/"response.json"
            raw = path.read_bytes()
            if raw!=original.read(path.relative_to(root).as_posix()) or sha((step/"result.json").read_bytes())!=event["result_sha256"]:
                raise ValueError("Archived forecast is inconsistent with its ledger.")
            yield json.loads(raw)


def stage():
    forecasts = {}
    reconstruction = {}
    for tag,(directory,campaign) in REFERENCES.items():
        root = BENCHMARKS/directory
        state = root/"runs/_campaigns"/campaign
        approved = json.loads((state/"charter.approval.json").read_text())["fingerprints"]
        for name in ("runs/input/replay.npz","runs/input/manifest.json"):
            raw=(root/name).read_bytes()
            if sha(raw)!=approved[f"source:{name}"]:
                raise ValueError("Candidate library or measured prefix control differs.")
            write(name,raw)
        for block in verified_sources(root,state):
            libraries=forecasts.setdefault(str(block["start_id"]),{})
            for lib in block["libraries"]:
                row,=(row for row in lib["checkpoints"] if row["checkpoint"]==20)
                if tag=="pima":
                    record={name:row[name] for name in ("eligible","mean","xrd_decoder")}
                else:
                    record={"eligible":row["eligible"],"mean":row["property"]["pca"]["mean"],
                            "spectrum":row["spectrum"]["pca"]}
                libraries.setdefault(lib["library"],{})[tag]=record
        raw=(root/"score.py").read_bytes()
        if sha(raw)!=approved["execution:score"]:
            raise ValueError("Archive reconstruction source differs.")
        source=raw.decode()
        name="restore_spectra" if tag=="pima" else "decode"
        node=next(n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name==name)
        reconstruction[name]=ast.get_source_segment(source,node)
        if tag=="pca":
            write("runs/input/worker/baseline_score.py",raw)
            target=json.loads((state/"ssh-job.json").read_text())["target"]
            write("runs/input/ssh-target.json",(json.dumps(target,indent=2)+"\n").encode())
    if len(forecasts)!=12 or any(len(block)!=8 for block in forecasts.values()):
        raise ValueError("Expected 96 matched prefixes.")
    write("runs/input/forecast-pairs.json",(json.dumps(forecasts)+"\n").encode())
    write("reconstruction.py",
          ("import numpy as np\n\n\n"+"\n\n\n".join(reconstruction.values())+"\n").encode())


if __name__=="__main__":
    stage()
