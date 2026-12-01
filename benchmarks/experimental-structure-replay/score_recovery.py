"""Finish a sealed experimental replay after its NumPy integer JSON write fails."""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

TUNED_CAMPAIGN = "p4-experimental-structure-replay-v1"
SCORER_SHA256 = "b457f5e92c5ce33aa7c5e4f8ceb7f4b05a7fb2b9959ca300f86fd7ce7516f266"


def native_integer(value):
    if isinstance(value, np.integer):
        return int(value)
    raise TypeError(f"Unexpected object supplied to JSON: {type(value).__name__}")


def score(original, charter):
    sys.path.insert(0, str(Path(__file__).resolve().parent / "source"))
    sys.path.insert(0, str(original.parent))
    spec = importlib.util.spec_from_file_location("frozen_score", original)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.json = SimpleNamespace(loads=json.loads,
                                  dumps=lambda value, **kw: json.dumps(value, default=native_integer, **kw))
    sys.argv = [str(original), str(charter)]
    module.main()


def recover(charter, trajectory_job):
    from research_factory import generic_campaign, ssh_campaign

    root = Path("project").resolve()
    loaded = generic_campaign.load_charter(charter, root)
    assert loaded["charter_id"] == TUNED_CAMPAIGN
    source = root / loaded["execution"]["score"]
    assert hashlib.sha256(source.read_bytes()).hexdigest() == SCORER_SHA256
    state = generic_campaign._state(root, loaded)
    completed = sorted(e["step"] for e in generic_campaign._events(root, loaded) if e["type"] == "completed")
    assert completed == list(range(1, 25))
    assert generic_campaign.campaign_status(charter, root)["status"] == "complete"
    assert (Path("..") / "job-id").read_text().strip() == trajectory_job
    assert not (Path("..") / "result.zip").exists()
    scoring_job = os.environ["SLURM_JOB_ID"]
    summary = state / "summary"
    summary.mkdir(exist_ok=True)
    (summary / "scoring-recovery.json").write_text(
        json.dumps({"trajectory_job": trajectory_job, "scoring_job": scoring_job, "blocks_reused": len(completed),
                    "original_score_sha256": SCORER_SHA256,
                    "repair_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    "change": "Serialize NumPy integer counts as native Python integers."}, indent=2)+"\n",
        encoding="utf-8",
    )

    def run_only_scorer(args, **kwargs):
        assert list(args) == [sys.executable, str(source), str(charter)]
        return subprocess.run([sys.executable, str(Path(__file__).resolve()),
                               "--score", str(source), str(charter)], **kwargs)

    # The archive's job tag identifies the Slurm job that made the selections.
    # The separate scoring job is recorded in scoring-recovery.json.
    with patch.dict(os.environ, SLURM_JOB_ID=trajectory_job), \
            patch.object(ssh_campaign, "subprocess", SimpleNamespace(run=run_only_scorer)):
        ssh_campaign._worker(charter)


if __name__ == "__main__":
    if sys.argv[1] == "--score":
        score(Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve())
    else:
        recover(Path(sys.argv[1]).resolve(), sys.argv[2])
