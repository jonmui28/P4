"""Score the matched two-by-two design and preserve the measured comparator."""

import csv
import json
from pathlib import Path
import sys

import numpy as np
from scipy.stats import t

from research_factory import generic_campaign as campaign, tracking


ROOT = Path(__file__).resolve().parent
ARMS = ("x2_only", "intact_mean", "intact_integrated", "shuffled_mean", "shuffled_integrated")


def evaluate(blocks, archived, names, measured):
    if [block["start"] for block in blocks] != list(range(8)):
        raise ValueError("All eight ordered start blocks are required.")
    arms = {arm: np.empty((8, 8, 11)) for arm in ARMS}
    table, diagnostics = [], []
    for start, block in enumerate(blocks):
        if [row["library"] for row in block["trajectories"]] != names:
            raise ValueError("A block has an incomplete or reordered set of libraries.")
        for slot, row in enumerate(block["trajectories"]):
            name = names[slot]
            control = archived[start][name]["paths"]
            initial = control["x2_only"][:10]
            if set(row["paths"]) != set(ARMS) or row["zero_width_parity"] != 1:
                raise ValueError("A path or zero-width check is missing.")
            for arm, path in row["paths"].items():
                ids, regret = path["ids"], np.asarray(path["regret_pp"])
                if len(ids) != 20 or len(set(ids)) != 20 or ids[:10] != initial or (arm in control and ids != control[arm]):
                    raise ValueError("A path does not match its archive or shared start.")
                if regret.shape != (11,) or not np.all(np.isfinite(regret)) or np.any(np.diff(regret) > 1e-10):
                    raise ValueError("Invalid best-so-far regret curve.")
                arms[arm][slot, start] = regret
                table.extend({"library": name, "start": start, "arm": arm, "observations": n, "candidate": ids[n - 1],
                              "regret_pp": regret[n - 10]} for n in range(10, 21))
            if len(row["shuffles"]) != 20 or len(row["quadrature"]) != 10:
                raise ValueError("Incomplete shuffle and quadrature controls.")
            shared = {}
            for entry in row["shuffles"]:
                history = tuple(row["paths"][entry["arm"]]["ids"][:entry["measurement"] - 1])
                sources = entry["sources"]
                if sorted(history) != sorted(sources) or any(source == actual for source, actual in zip(sources, history)):
                    raise ValueError("A shuffled path used an unmeasured XRD source or retained a fixed point.")
                if shared.setdefault(history, sources) != sources:
                    raise ValueError("The common histories received different shuffles.")
            diagnostics.extend({"library": name, "start": start, **entry} for entry in row["quadrature"])
    for regret in arms.values():
        np.testing.assert_array_equal(regret[:, :, 0], arms["x2_only"][:, :, 0])
    intact = arms["intact_mean"] - arms["intact_integrated"]
    shuffled = arms["shuffled_mean"] - arms["shuffled_integrated"]
    contrasts = {"pairing_by_integration": intact - shuffled, "integration_intact": intact,
                 "integration_shuffled": shuffled, "intact_integrated_over_x2": arms["x2_only"] - arms["intact_integrated"],
                 "intact_mean_over_x2": arms["x2_only"] - arms["intact_mean"],
                 "intact_over_shuffled_integrated": arms["shuffled_integrated"] - arms["intact_integrated"]}
    cutoff = t.ppf(.975, 7)

    def estimate(array):
        values = array.mean(axis=1)
        mean = float(values.mean())
        extent = float(cutoff * values.std(ddof=1) / np.sqrt(len(values)))
        return {"mean": mean, "interval95": [mean - extent, mean + extent], "positive_libraries": int(np.sum(values > 1e-10))}

    frames = [{"observations": n, "arms": {arm: float(values[:, :, i].mean()) for arm, values in arms.items()},
               "contrasts": {key: estimate(values[:, :, i]) for key, values in contrasts.items()}}
              for i, n in enumerate(range(10, 21))]
    result = {"libraries": len(names), "starts": 64, "trajectories": 320, "new_trajectories": 128,
              "archived_slots": 6400, "new_simulated_choices": 1280, "physical_measurements": 0,
              "shuffles_verified": 1280, "zero_width_parity": 64, "endpoint": frames[-1],
              "nbvmno_endpoint": measured, "regret_curve": frames,
              "exact_optimum_hits": {arm: int(np.sum(values[:, :, -1] <= 1e-10)) for arm, values in arms.items()},
              "library_endpoint": [{"library": name, **{key: float(values[i, :, -1].mean()) for key, values in contrasts.items()}}
                                   for i, name in enumerate(names)],
              "quadrature": {"disagreements": sum(row["candidate"] != row["check_choice"] for row in diagnostics),
                             "material_disagreements": [row for row in diagnostics if row["score_gap"] > 0.002],
                             "different_from_mean_on_same_history": sum(row["candidate"] != row["local_mean_choice"] for row in diagnostics)}}
    return result, table, diagnostics


def main():
    path = Path(sys.argv[1])
    charter = campaign.load_charter(path, ROOT)
    state = campaign._state(ROOT, charter)
    completed = [row for row in campaign._events(ROOT, charter) if row["type"] == "completed"]
    blocks = [json.loads((state / f"steps/{row['step']:04d}/response.json").read_bytes()) for row in completed]
    sources = ROOT / "runs/input"
    archived = json.loads((sources / "archived-controls.json").read_bytes())
    names = [row["id"] for row in json.loads((sources / "validation-manifest.json").read_bytes())["libraries"]]
    measured = json.loads((sources / "nbvmno-reference.json").read_bytes())
    result, table, diagnostics = evaluate(blocks, archived, names, measured)
    output = state / "summary"
    output.mkdir(exist_ok=True)
    (output / "summary.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    for name, rows in (("regret-trajectories.csv", table), ("quadrature.csv", diagnostics),
                       ("library-endpoints.csv", result["library_endpoint"])):
        with (output / name).open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    last = completed[-1]
    client = tracking.recorded_client(ROOT, last["mlflow_tracking_uri"])
    for frame in result["regret_curve"]:
        for arm, value in frame["arms"].items():
            client.log_metric(last["mlflow_run_id"], f"synthetic_d_pairing.regret.{arm}", value, step=frame["observations"])
        for key, measure in frame["contrasts"].items():
            client.log_metric(last["mlflow_run_id"], f"synthetic_d_pairing.gain.{key}", measure["mean"], step=frame["observations"])
    client.log_artifacts(last["mlflow_run_id"], str(output), artifact_path="campaign_summary")


if __name__ == "__main__":
    main()
