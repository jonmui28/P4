"""Pin the model, shuffle rule, original trajectories, and measured comparison."""

from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np


ROOT = Path(__file__).resolve().parent


def main(benchmarks):
    source = benchmarks / "p4-pima-sequential-ei"
    prior = source / "runs/_campaigns/p4-pima-sequential-ei-v1"
    measured = benchmarks / "p4-nbvmno-pima-ie"
    measured_state = measured / "runs/_campaigns/p4-nbvmno-pima-ie-v1"
    pins = json.loads((prior / "charter.approval.json").read_bytes())["fingerprints"]
    measured_pins = json.loads((measured_state / "charter.approval.json").read_bytes())["fingerprints"]
    output = ROOT / "runs/input"
    output.mkdir(exist_ok=True, parents=True)
    for path, target, key, approved in (
        (source / "historical_worker.py", "pima_policy.py", "source:historical_worker.py", pins),
        (source / "reference_model.py", "reference_model.py", "source:reference_model.py", pins),
        (measured / "historical_worker.py", "pairing_policy.py", "source:historical_worker.py", measured_pins),
        *((source / "runs/input" / name, name, f"source:runs/input/{name}", pins) for name in (
            "validation.npz", "validation-manifest.json", "replay-rows.json", "calibration.json", "legacy-controls.json")),
    ):
        data = path.read_bytes()
        if sha256(data).hexdigest() != approved[key]:
            raise ValueError(f"Approved historical input changed: {path}.")
        (output / target).write_bytes(data)
    events = [json.loads(line) for line in (prior / "events.jsonl").read_text(encoding="utf-8").splitlines()]
    responses = [event for event in events if event["type"] == "completed"]
    if [event["step"] for event in responses] != list(range(1, 9)):
        raise ValueError("The full eight-block #39 archive is required.")
    manifest = json.loads((output / "validation-manifest.json").read_bytes())
    rows = []
    with np.load(output / "validation.npz", allow_pickle=False) as fixture:
        values, histories = fixture["y"], fixture["histories"]
    with ZipFile(prior / "result.zip") as archive:
        steps = []
        for event in responses:
            path = f"steps/{event['step']:04d}"
            raw = (prior / path / "response.json").read_bytes()
            if (sha256((prior / path / "result.json").read_bytes()).hexdigest() != event["result_sha256"]
                    or raw != archive.read(f"runs/_campaigns/{prior.name}/{path}/response.json")):
                raise ValueError(f"The #39 archived response differs for step {event['step']}.")
            steps.append(raw)
    for start, raw in enumerate(steps):
        response = json.loads(raw)
        if response["start"] != start or [row["library"] for row in response["trajectories"]] != [
            lib["id"] for lib in manifest["libraries"]
        ]:
            raise ValueError("The archived blocks do not match the ordered libraries.")
        matched = {}
        for slot, trajectory in enumerate(response["trajectories"]):
            paths = {"x2_only": histories[slot, start, :20].tolist(),
                     "intact_mean": trajectory["paths"]["mean_only"]["indices"],
                     "intact_integrated": trajectory["paths"]["integrated"]["indices"]}
            for original, label in (("mean_only", "intact_mean"), ("integrated", "intact_integrated")):
                np.testing.assert_array_equal(values[slot, paths[label]], trajectory["paths"][original]["observed_y"])
            if any(len(set(ids)) != 20 or ids[:10] != paths["x2_only"][:10] for ids in paths.values()):
                raise ValueError("The archived paths do not share the exact initial data.")
            matched[trajectory["library"]] = {"paths": paths, "diagnostics": trajectory["diagnostics"]}
        rows.append(matched)
    measured_raw = (measured_state / "summary/summary.json").read_bytes()
    with ZipFile(measured_state / "result.zip") as archive:
        if measured_raw != archive.read(f"runs/_campaigns/{measured_state.name}/summary/summary.json"):
            raise ValueError("The #40 score differs from its worker archive.")
    comparison = json.loads(measured_raw)
    if comparison["starts"] != 24 or comparison["endpoint"]["observations"] != 20:
        raise ValueError("The measured reference differs from #40.")
    (output / "nbvmno-reference.json").write_text(json.dumps(comparison["endpoint"]), encoding="utf-8")
    (output / "archived-controls.json").write_text(json.dumps(rows), encoding="utf-8")
    (output / "ssh-target.json").write_bytes((source / "runs/input/ssh-target.json").read_bytes())


if __name__ == "__main__":
    main(Path(sys.argv[1]))
