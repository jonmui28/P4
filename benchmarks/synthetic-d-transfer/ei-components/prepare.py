"""Package paired development histories from verified worker output."""
import gzip
import json
from pathlib import Path

import numpy as np
from archive_input import source, verified_responses

ROOT = Path(__file__).resolve().parent
SPLIT = "development"
CHECKPOINTS = (10, 19, 39, 59)


def prepare():
    root, _, _, _, approval, meta = source(SPLIT)
    key = f"runs/input/{SPLIT}.npz"
    fixture_path = root / key
    from research_factory.approval import sha256_file
    if sha256_file(fixture_path) != approval["fingerprints"][f"source:{key}"]:
        raise ValueError("Archived candidate properties differ from the approved input.")
    with np.load(fixture_path, allow_pickle=False) as array:
        outcomes, starts = array["y"], array["starts"]
    blocks = []
    inventory = {(method, label, checkpoint) for method, labels in (("pca", (100,)), ("nmf", (100, 101)))
                 for label in labels for checkpoint in CHECKPOINTS}
    for start, response, provenance in verified_responses(SPLIT):
        items = []
        for i, block in enumerate(response["libraries"]):
            baseline, = [entry for entry in block["trajectories"] if entry["arm"] == "composition"]
            choices = [row["candidate"] for row in baseline["rows"]]
            if (len(set(choices)) != 60 or choices[:10] != starts[start].tolist()
                    or block["initial"] != choices[:10]
                    or not np.array_equal(outcomes[i][choices], [row["property"] for row in baseline["rows"]])):
                raise ValueError(f"Archived histories are inconsistent in {block['library']} start {start}.")
            keyed = {}
            for query in block["diagnostics"]:
                identifier = (query["method"], query["model_seed"], query["checkpoint"])
                if identifier in keyed or identifier not in inventory:
                    raise ValueError("A diagnostic is duplicated or outside the frozen inventory.")
                keyed[identifier] = query
            for method, seed, checkpoint in sorted(inventory):
                item = {"library": block["library"], "method": method, "seed": seed,
                        "checkpoint": checkpoint, "history": choices[:checkpoint]}
                query = keyed.get((method, seed, checkpoint))
                if query is not None:
                    item["eligible"] = query["eligible"]
                    for arm in ("predicted", "oracle"):
                        item[arm] = {name: query[arm][name] for name in ("candidate", "mean", "std", "ei")}
                    item["incumbent"] = baseline["rows"][checkpoint - 1]["best"]
                items.append(item)
        blocks.append({"start": start, "records": items, "source": provenance})
    payload = {"split": SPLIT, "library_order": [entry["id"] for entry in meta["libraries"]],
               "outcomes": outcomes.tolist(), "blocks": blocks}
    encoded = gzip.compress(json.dumps(payload, allow_nan=False, separators=(",", ":")).encode("utf-8"), mtime=0)
    destination = ROOT / "runs/input/query-archive.json.gz"
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() and destination.read_bytes() != encoded:
        raise ValueError("Staged archive changed.")
    if not destination.exists():
        with destination.open("xb") as handle:
            handle.write(encoded)
    print(f"Staged {sum(len(b['records']) for b in blocks)} archived histories from {SPLIT}.")


if __name__ == "__main__":
    prepare()
