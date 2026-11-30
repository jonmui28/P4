"""Compute the paired difference of differences for one archived start."""
import json
from pathlib import Path
import sys
from statistics import mean

INPUT = Path(__file__).resolve().parent / "runs/input/archived-regret.json"
METHODS = ("pca", "nmf")


def interactions(cells):
    contrasts = {}
    for method in METHODS:
        benefit = {key: row["composition"] - row[method] for key, row in cells.items()}
        map1 = benefit["m1_p2"] - benefit["m1_p1"]
        map2 = benefit["m2_p2"] - benefit["m2_p1"]
        contrasts[method] = {"benefit": benefit, "m1_p2_minus_p1": map1,
                             "m2_p2_minus_p1": map2, "interaction": map1 - map2}
    return contrasts


def main():
    request_path, response_path = map(Path, sys.argv[1:])
    request = json.loads(request_path.read_text(encoding="utf-8"))
    start = request["inputs"]["start"]
    if request["schema_version"] != 1 or type(start) is not int or not 0 <= start < 12:
        raise ValueError("Invalid replay index.")
    source = json.loads(INPUT.read_text(encoding="utf-8"))["starts"][start]
    if source["start"] != start:
        raise ValueError("Replay input is not in matched-start order.")
    detailed = interactions(source["cells"])
    effects = {f"{method}_interaction": row["interaction"] for method, row in detailed.items()}
    response = {"measurement_id": request["measurement_id"], "start": start,
                "parent_mlflow_run_id": source["mlflow_run_id"], "methods": detailed,
                "observations": {**effects, "mean_interaction": mean(effects.values()), "new_acquisitions": 0}}
    response_path.write_text(json.dumps(response, allow_nan=False)+"\n",encoding="utf-8")


if __name__ == "__main__":
    main()
