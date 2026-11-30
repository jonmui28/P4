"""Stage byte-identical archive members and freeze the composition-only starts."""

import hashlib
import io
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np

from sd_study import INPUT, ORACLE, ROOT, SIMPLEX, START_DESIGNS, STARTS, read_library, starting_indices

MEMBER_PREFIX = "PIMA_oracle_ablation_N0_10_T60_R50/Synthetic_D/diagnostics/"
MEMBERS = {
    "candidate_library_used.npz": (INPUT, "c946f0a06782fa35c8c3f2a226bcd9aae522e345a9c9b945841dcd40565d7eb6"),
    "oracle_structure.npz": (ORACLE, "a5b37f493eadd55e562de67707257ee533b01de859f07098334a9f87933c72d3"),
}


def stage(archive_path):
    checked = {}
    with ZipFile(archive_path) as archive:
        for name, (destination, digest) in MEMBERS.items():
            payload = archive.read(MEMBER_PREFIX + name)
            if hashlib.sha256(payload).hexdigest() != digest:
                raise ValueError(f"Archived {name} did not match the pinned Synthetic D digest.")
            checked[destination] = payload
    with np.load(io.BytesIO(checked[INPUT]), allow_pickle=False) as archive:
        composition = archive["x2"]
    starts = {str(index): starting_indices(composition @ SIMPLEX, index) for index in STARTS}
    checked[START_DESIGNS] = (json.dumps(starts, indent=2) + "\n").encode()
    read_library(io.BytesIO(checked[INPUT]))
    with np.load(io.BytesIO(checked[ORACLE]), allow_pickle=False) as oracle:
        phases = oracle["phase_fractions"]
        if (not np.array_equal(oracle["x2"], composition) or phases.shape != (177, 3)
                or not np.isfinite(phases).all() or np.any(phases < 0)
                or not np.allclose(phases.sum(axis=1), 1)):
            raise ValueError("Retrospective phase oracle differs from the archived candidate order or simplex.")
    for path, payload in checked.items():
        if path.exists() and path.read_bytes() != payload:
            raise ValueError(f"Existing {path.relative_to(ROOT)} differs from the reviewed input.")
    for path, payload in checked.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            with path.open("xb") as handle:
                handle.write(payload)
    print(f"Verified {len(STARTS)} frozen starts and the two synthetic archive members.")


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
