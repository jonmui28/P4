"""Copy exact reference code and parity inputs without fitting or generating libraries."""

import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
TRANSFER = ROOT.parent
BENCHMARKS = TRANSFER.parent
INPUT = ROOT / "runs/input"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def stage_file(relative, raw):
    path = INPUT / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        if path.read_bytes() != raw:
            raise ValueError(f"Existing staged input differs: {relative}.")
        return
    with path.open("xb") as file:
        file.write(raw)


def read_approval(state):
    return json.loads((state / "charter.approval.json").read_text())["fingerprints"]


def copy_approved(root, fingerprints, name, destination):
    raw = (root / name).read_bytes()
    if digest(raw) != fingerprints[f"source:{name}"]:
        raise ValueError(f"Frozen source differs: {name}.")
    stage_file(destination, raw)


def archived_start_zero(root, state, expected):
    path = state / "result.zip"
    if digest(path.read_bytes()) != expected:
        raise ValueError("Original Locust archive checksum differs.")
    relative = state.relative_to(root) / "steps/0001/response.json"
    with ZipFile(path) as archive:
        raw = archive.read(relative.as_posix())
    if raw != (root / relative).read_bytes():
        raise ValueError("Archived reference response differs.")
    response = json.loads(raw)
    if response["start_id"] != 0:
        raise ValueError("Reference is not the first start.")
    return response


def stage():
    base = TRANSFER / "sequential-pairing"
    baseline_state = base / "runs/_campaigns/p4-synthetic-d-sequential-pairing-v1"
    baseline_fingerprints = read_approval(baseline_state)
    for name in ("sd_policy.py", "sd_study.py"):
        copy_approved(base, baseline_fingerprints, f"runs/input/worker/{name}", f"worker/{name}")
    copy_approved(base, baseline_fingerprints, "runs/input/fresh-d.npz", "parity/baselines.npz")
    baseline_manifest = (base / "runs/input/manifest.json").read_bytes()
    if digest(baseline_manifest) != baseline_fingerprints["source:runs/input/manifest.json"]:
        raise ValueError("Approved sequential generator manifest differs.")
    for name, sha in json.loads(baseline_manifest)["fixture_source_sha256"].items():
        raw = (TRANSFER / name).read_bytes()
        if digest(raw) != sha:
            raise ValueError(f"Original generator input differs: {name}.")
        stage_file(f"worker/{name}", raw)
    original = (BENCHMARKS / "synthetic-d/runs/input/synthetic-d.npz").read_bytes()
    if digest(original) != json.loads(baseline_manifest)["reference_sha256"]:
        raise ValueError("Original composition and diffraction grid differs.")
    stage_file("candidate-grid.npz", original)
    manifests = [json.loads(baseline_manifest)]
    for relative in ("runs/input/manifest.json", "runs/transfer-v2/manifest.json"):
        manifests.append(json.loads((TRANSFER / relative).read_text(encoding="utf-8")))
    used_seeds = sorted({int(entry[key]) for manifest in manifests for entry in manifest["libraries"]
                         for key in ("phase_seed", "property_seed")})
    stage_file("prior-seeds.json", (json.dumps(used_seeds) + "\n").encode())
    source = BENCHMARKS / "pca-tuned-ridge-gp"
    tuned_state = source / "runs/_campaigns/p4-pca-tuned-ridge-gp-v1"
    tune_fingerprints = read_approval(tuned_state)
    raw = (source / "measurement.py").read_bytes()
    if digest(raw) != tune_fingerprints["measurement"]:
        raise ValueError("Likelihood tuning differs from the approved issue 25 implementation.")
    stage_file("worker/tuned_reference.py", raw)
    copy_approved(source, tune_fingerprints, "runs/input/worker/ei_reference.py", "worker/ei_reference.py")
    copy_approved(source, tune_fingerprints, "runs/input/replay.npz", "parity/tuned.npz")
    old_base = archived_start_zero(base, baseline_state,
        "c5f5fe0813bdd8cfe988f32ac302ff621e4c4dd25efe8285a13f91b55ec4bfe6")
    old_tuned = archived_start_zero(source, tuned_state,
        "cd5e09d9a102f48b6d0bbde784a59761d2da3db90f7de45ee6b99cc2e815e354")
    controls = {
        "baselines": [{arm: [row["candidate"] for row in block["trajectories"][arm]]
                       for arm in ("composition", "pca")} for block in old_base["libraries"]],
        "tuned": [{str(row["checkpoint"]): {name: row["choices"][name] for name in
                    ("matern32_gp_mean", "matern32_gp_integrated")} for row in lib["checkpoints"]}
                  for lib in old_tuned["libraries"]],
    }
    stage_file("parity/controls.json", (json.dumps(controls) + "\n").encode())
    target = json.loads((tuned_state / "ssh-job.json").read_text())["target"]
    stage_file("ssh-target.json", (json.dumps(target, indent=2) + "\n").encode())
    print("Staged frozen sequential baselines, generator and tuning parity inputs.")


if __name__ == "__main__":
    stage()
