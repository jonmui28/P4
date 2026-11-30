"""Stage checked early histories and pinned trajectory code for the pairing control."""
import gzip
import json
from pathlib import Path

from research_factory import generic_campaign as campaign
from archive_input import verified_responses

ROOT=Path(__file__).resolve().parent
PARENT=ROOT.parent/"interpolated-mean"
CID="p4-transfer-interpolated-mean-replay-v1"
INPUT=ROOT/"runs/input"


def save(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        if path.read_bytes()!=raw:
            raise ValueError(f"Pinned input differs: {path.name}")
    else:
        with path.open("xb") as handle:
            handle.write(raw)


def prepare():
    from research_factory.approval import sha256_file
    charter_path=PARENT/"campaigns"/f"{CID}.json"
    charter=campaign.load_charter(charter_path,PARENT)
    approval=campaign._approval(charter_path,PARENT,charter)
    if campaign.campaign_status(charter_path,PARENT)["status"]!="complete":
        raise ValueError("Pairing replay requires the complete verified prior run.")
    def original(name):
        path=PARENT/f"runs/input/{name}"
        if sha256_file(path)!=approval["fingerprints"][f"source:runs/input/{name}"]:
            raise ValueError(f"Pinned source differs: {name}")
        return path.read_bytes()
    for name in ("development.npz","holdback.npz","worker/sd_policy.py","worker/sd_study.py"):
        save(INPUT/name,original(name))
    archive=json.loads(gzip.decompress(original("histories.json.gz")))
    for split,meta in archive.items():
        for start,response,provenance in verified_responses(split):
            block=meta["cases"][start]
            if block["provenance"]!=provenance or block["start"]!=start:
                raise ValueError("Matched history provenance differs.")
            for case,prior in zip(block["libraries"],response["libraries"],strict=True):
                if case["library"]!=prior["library"]:
                    raise ValueError("Archived library IDs differ.")
                baseline,=[entry for entry in prior["trajectories"] if entry["arm"]=="composition"]
                choices=[row["candidate"] for row in baseline["rows"]]
                case["composition_refs"]={}
                for checkpoint in (10,19):
                    if any(row["history"]!=choices[:checkpoint] for row in case["records"]
                           if row["checkpoint"]==checkpoint):
                        raise ValueError("Common observed candidates differ.")
                    case["composition_refs"][str(checkpoint)]=choices[checkpoint]
    raw=json.dumps(archive,separators=(",",":"),allow_nan=False).encode("utf-8")
    save(INPUT/"pairing-histories.json.gz",gzip.compress(raw,mtime=0))
    print("Verified the 192 common histories and their archived composition reference choices.")


if __name__=="__main__":
    prepare()
