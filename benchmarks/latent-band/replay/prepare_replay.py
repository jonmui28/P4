"""Pin the parent calibration trajectories for the matched-state replay."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from research_factory import generic_campaign as campaign, tracking
from research_factory.approval import sha256_file

from p4_latent_band import DEVELOPMENT_SEEDS


def main():
    root = Path(__file__).resolve().parent
    parent = root.parent
    parent_charter = parent / "campaigns/p4-latent-band-calibration-v1.json"
    charter = campaign.load_charter(parent_charter, parent)
    parent_state = campaign._state(parent, charter)
    approval = campaign._approval(parent_charter, parent, charter, verify_current_environment=False)
    status = campaign.campaign_status(parent_charter, parent, verify_current_approval=False)
    if status["status"] != "complete" or status["completed_steps"] != len(DEVELOPMENT_SEEDS):
        raise ValueError("The parent calibration ledger is incomplete.")
    worker = json.loads((parent_state / "worker.json").read_text(encoding="utf-8"))
    for name in ("p4_benchmark.py", "p4_policy.py", "p4_latent_band.py"):
        if sha256_file(root / name) != approval["fingerprints"][f"source:{name}"]:
            raise ValueError(f"Replay source differs from the parent approval: {name}")
    events = [event for event in campaign._events(parent, charter) if event["type"] == "completed"]
    blocks = {}
    client = tracking.recorded_client(parent, events[0]["mlflow_tracking_uri"])
    with TemporaryDirectory() as temp:
        for seed, event in zip(DEVELOPMENT_SEEDS, events, strict=True):
            step = parent_state / "steps" / f'{event["step"]:04d}'
            request = json.loads((step / "request.json").read_text(encoding="utf-8"))
            run = tracking.get_run(client, event["mlflow_run_id"])
            if (request["inputs"]["seed"] != seed or run.data.params["seed"] != str(seed)
                    or run.data.tags.get("slurm_job_id") != worker["slurm_job_id"]):
                raise ValueError(f"Archive provenance differs for seed {seed}.")
            source = step / "response.json"
            directory = Path(temp) / str(seed)
            directory.mkdir()
            archived = Path(client.download_artifacts(run.info.run_id, "response.json", str(directory)))
            if sha256_file(archived) != sha256_file(source):
                raise ValueError(f"Local and tracked response differ for seed {seed}.")
            response = json.loads(source.read_text(encoding="utf-8"))
            trace = response["arms"]["composition_only"]["trajectory"]
            if len(trace) != 20 or response["evaluator"]["learned_xrd_arms"] or response["evaluator"]["holdback_slots"]:
                raise ValueError(f"Unexpected archived trajectory for seed {seed}.")
            blocks[str(seed)] = {
                "parent_mlflow_run_id": run.info.run_id,
                "parent_response_sha256": sha256_file(source),
                "trajectory": [{key: entry[key] for key in ("step", "candidate_index", "x2", "y", "best_so_far")}
                               for entry in trace],
                "starts": response["evaluator"]["start_indices"],
            }
    output = root / "runs/input/calibration-histories.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({"parent_charter_id": charter["charter_id"],
                                  "parent_charter_sha256": approval["charter_sha256"],
                                  "parent_slurm_job_id": worker["slurm_job_id"],
                                  "worker_packages": worker["packages"], "blocks": blocks},
                                 allow_nan=False, indent=2) + "\n", encoding="utf-8")
    print(f"Pinned {len(blocks)} original trajectories. New acquisitions: 0.")


if __name__ == "__main__":
    main()
