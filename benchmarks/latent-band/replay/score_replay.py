"""Aggregate audited replay blocks equally across evaluable seeds."""

import csv
import json
from pathlib import Path
from statistics import mean
import sys

from research_factory import generic_campaign as campaign, tracking
from p4_latent_band import ARM_NAMES, DEVELOPMENT_SEEDS
from p4_replay import PAIRS


def main():
    root = Path(__file__).resolve().parent
    charter = campaign.load_charter(Path(sys.argv[1]), root)
    state = campaign._state(root, charter)
    completed = [event for event in campaign._events(root, charter) if event["type"] == "completed"]
    rows, state_rows, gaps = [], [], []
    for seed, event in zip(DEVELOPMENT_SEEDS, completed, strict=True):
        step = state / "steps" / f'{event["step"]:04d}'
        response = json.loads((step / "response.json").read_text(encoding="utf-8"))
        audit = response["audit"]
        observations = response["observations"]
        n = observations["scored_states"]
        if (audit["seed"] != seed or observations["new_acquisitions"] != 0 or n != len(response["states"])
                or observations["verified_states"] != n or observations["choice_evaluations"] != 3*n
                or n + len(audit["gaps"]) != 14):
            raise ValueError(f"Replay audit or denominator differs for seed {seed}.")
        rows.append({"seed": seed, **observations, **{f"{k}_different": v for k,v in audit["disagreement_counts"].items()},
                     **{f"{k}_mean_gain": v for k,v in audit["mean_gains"].items()},
                     **{f"{k}_gain_difference": v for k,v in audit["mean_gain_differences"].items()}})
        for record in response["states"]:
            state_rows.append({"seed":seed,"step":record["step"],"incumbent":record["incumbent"],
                               "eligible_count":record["eligible_count"],
                               **{f"{arm}_candidate": index for arm,index in record["top_candidate_ids"].items()},
                               **{f"{arm}_gain": gain for arm,gain in record["gains"].items()}})
        gaps.extend({"seed":seed, **gap} for gap in audit["gaps"])
    evaluable = [row for row in rows if row["scored_states"]]
    scored = sum(row["scored_states"] for row in rows)
    choice_totals = {pair: sum(row[f"{pair}_different"] for row in evaluable) for pair in PAIRS}
    gains = {arm: mean(row[f"{arm}_mean_gain"] for row in evaluable) if evaluable else None for arm in ARM_NAMES}
    contrasts = {pair: mean(row[f"{pair}_gain_difference"] for row in evaluable) if evaluable else None
                 for pair in PAIRS}
    summary = {"charter_id":charter["charter_id"],"measurements":len(rows),"planned_states":112,
               "verified_states":scored,"scored_states":scored,"evaluable_seeds":len(evaluable),
               "choice_evaluations":3*scored,"new_acquisitions":0,"holdback_acquisitions":0,
               "choice_disagreement_counts":choice_totals,
               "choice_disagreement_fraction":{key:value/scored if scored else None for key,value in choice_totals.items()},
               "mean_gains_equal_seed_weight":gains,"mean_gain_differences_equal_seed_weight":contrasts,
               "seed_results":rows,"gaps":gaps}
    destination = state / "summary"
    destination.mkdir(exist_ok=True)
    (destination/"summary.json").write_text(json.dumps(summary, allow_nan=False, indent=2)+"\n",encoding="utf-8")
    for filename, values in (("seed-results.csv", rows), ("matched-states.csv", state_rows), ("gaps.csv", gaps)):
        if values:
            with (destination / filename).open("w",encoding="utf-8",newline="") as out:
                writer = csv.DictWriter(out,fieldnames=list(values[0]))
                writer.writeheader()
                writer.writerows(values)
    last = completed[-1]
    client = tracking.recorded_client(root,last["mlflow_tracking_uri"])
    for key,value in {**{f"gain.{arm}": value for arm,value in gains.items()},
                      **{f"contrast.{pair}": value for pair,value in contrasts.items()},
                      **{f"disagreement.{pair}": value for pair,value in choice_totals.items()},
                      "scored_states":scored,"evaluable_seeds":len(evaluable),"new_acquisitions":0}.items():
        if value is not None:
            client.log_metric(last["mlflow_run_id"],f"replay.{key}",value)
    client.log_artifacts(last["mlflow_run_id"],str(destination),artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
