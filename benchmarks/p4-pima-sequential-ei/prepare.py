"""Copy the archived #38 inputs and freeze the exact calibrated variance scales."""

from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys


ROOT = Path(__file__).resolve().parent


def main():
    source = Path(sys.argv[1])
    archive = source / "runs/input"
    output = ROOT / "runs/input"
    output.mkdir(exist_ok=True, parents=True)
    files = {"validation.npz": "validation.npz", "validation-manifest.json": "validation-manifest.json",
             "legacy-controls.json": "legacy-controls.json", "reference-choices.json": "reference-choices.json",
             "replay-rows.json": "replay-rows.json", "reference.npz": "replay.npz", "reference-manifest.json": "manifest.json",
             "ssh-target.json": "ssh-target.json"}
    for key, value in files.items():
        shutil.copyfile(archive / value, output / key)
    summary = source / "runs/_campaigns/p4-pima-latent-calibration-v1/summary/summary.json"
    prior = json.loads(summary.read_bytes())
    by_checkpoint = prior["checkpoints"]
    scales = {"source_issue": "https://github.com/jonmui28/P4/issues/38",
              "source_summary_sha256": sha256(summary.read_bytes()).hexdigest(),
              "scale_at_10": by_checkpoint["10"]["calibration"]["scale"],
              "scale_at_20": by_checkpoint["20"]["calibration"]["scale"],
              "inputs_sha256": {name: sha256((output / name).read_bytes()).hexdigest() for name in files}}
    (output / "calibration.json").write_text(json.dumps(scales, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
