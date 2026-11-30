"""Stage the frozen holdback and the approved development analysis code."""
import io
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parent
DEVELOPMENT = ROOT.parent / "development"
STATE = DEVELOPMENT / "runs/_campaigns/p4-synthetic-d-transfer-development-v2"
INPUT = ROOT / "runs/input"
sys.path.insert(0, str(DEVELOPMENT))
from prepare import MANIFEST, archive_entry, sha, starts_from_grid, verified


def stage():
    dev_approval = json.loads((STATE/"charter.approval.json").read_text(encoding="utf-8"))
    fingerprints = dev_approval["fingerprints"]
    dev_meta = json.loads(verified(DEVELOPMENT/"runs/input/manifest.json",
                                  fingerprints["source:runs/input/manifest.json"]))
    raw = verified(MANIFEST, dev_meta["fixture_manifest_sha256"])
    manifest = json.loads(raw)
    split = manifest["splits"]["holdback"]
    cells = [entry for entry in manifest["libraries"] if entry["split"] == "holdback"]
    if (manifest["fixture_family"] != "synthetic-d-transfer-v2" or not split["geometry_gate_passed"]
            or len({entry["id"] for entry in cells}) != 4 or len(cells) != 4
            or split["planned_start_seed"] != 20781977):
        raise ValueError("The pinned four-library holdback is required.")
    worker = verified(DEVELOPMENT/"measurement.py", fingerprints["measurement"])
    needle = b'INPUT / "development.npz"'
    if worker.count(needle) != 1:
        raise ValueError("The paired worker cannot be reused with a single input-path change.")
    files = {ROOT/"measurement.py": worker.replace(needle,b'INPUT / "holdback.npz"'),
             INPUT/"transfer_score.py": verified(DEVELOPMENT/"score_transfer.py", fingerprints["execution:score"])}
    for source in ("sd_policy.py","sd_study.py","score.py"):
        relative = f"runs/input/worker/{source}"
        files[ROOT/relative] = verified(DEVELOPMENT/relative, fingerprints[f"source:{relative}"])
    with archive_entry(MANIFEST.parent, manifest["common"], manifest["common_sha256"]) as common:
        x = common["x2"]
        ids = common["candidate_id"]
    if x.shape != (177,3) or not np.array_equal(ids, np.arange(len(x))):
        raise ValueError("The common candidate grid differs.")
    starts = starts_from_grid(x, split["planned_start_seed"])
    meta, spectra, outcomes, phases = [], [], [], []
    for entry in cells:
        phase = split["phase_seeds"].index(entry["phase_seed"])+1
        prop = split["property_seeds"].index(entry["property_seed"])+1
        meta.append({"id":entry["id"], "phase_index":phase, "property_index":prop,
                     "fixture_sha256":entry["sha256"]})
        for field, key, destination in (("xrd","x1",spectra),("property","y",outcomes),
                                        ("phase_truth","phase_fractions",phases)):
            relative = entry[field]
            with archive_entry(MANIFEST.parent,relative,entry["sha256"][relative]) as archive:
                destination.append(archive[key])
    if sorted((case["phase_index"],case["property_index"]) for case in meta) != [(1,1),(1,2),(2,1),(2,2)]:
        raise ValueError("Missing a crossed holdback cell.")
    if (np.shape(spectra) != (4,177,281) or np.shape(outcomes) != (4,177)
            or np.shape(phases) != (4,177,3) or not all(np.isfinite(v).all() for v in (spectra,outcomes,phases))
            or not np.allclose(np.sum(spectra,axis=2),1) or not np.allclose(np.sum(phases,axis=2),1)
            or np.any(np.ptp(outcomes,axis=1) <= 0)):
        raise ValueError("The frozen holdback arrays failed the worker data contract.")
    dataset = io.BytesIO()
    np.savez_compressed(dataset,x2=x,xrd=spectra,y=outcomes,phase_fractions=phases,starts=starts)
    files[INPUT/"holdback.npz"] = dataset.getvalue()
    metadata = {"split":"holdback","fixture_manifest_sha256":sha(raw),
                "start_seed":split["planned_start_seed"],"libraries":meta,
                "development_charter_sha256":dev_approval["charter_sha256"],
                "confirmation_margin":0.02,"require_positive_in_each_cell":True}
    files[INPUT/"manifest.json"] = (json.dumps(metadata,indent=2,allow_nan=False)+"\n").encode()
    for path,data in files.items():
        if path.exists() and path.read_bytes()!=data:
            raise ValueError(f"Already-staged holdback artifact differs: {path.name}")
    for path,data in files.items():
        if not path.exists():
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open("xb") as handle:
                handle.write(data)
    print("Verified four frozen holdback libraries, 12 matched starts, and unchanged policy implementation.")


if __name__=="__main__":
    stage()
