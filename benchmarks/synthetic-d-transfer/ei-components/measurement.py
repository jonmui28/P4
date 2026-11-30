"""Evaluate both components of expected improvement on frozen histories."""
import gzip
import json
from pathlib import Path
import sys

import numpy as np
from scipy.special import ndtr

INPUT = Path(__file__).resolve().parent / "runs/input/query-archive.json.gz"
ARMS = ("baseline", "mean_only", "uncertainty_only", "joint")
CONTRASTS = {
    "mean_gain": {"mean_only": 1, "baseline": -1},
    "uncertainty_gain": {"uncertainty_only": 1, "baseline": -1},
    "joint_gain": {"joint": 1, "baseline": -1},
    "mean_minus_uncertainty": {"mean_only": 1, "uncertainty_only": -1},
    "interaction": {"joint": 1, "mean_only": -1, "uncertainty_only": -1, "baseline": 1},
    "joint_minus_mean": {"joint": 1, "mean_only": -1},
    "joint_minus_uncertainty": {"joint": 1, "uncertainty_only": -1},
}


def expected_improvement(mean, deviation, incumbent):
    out = mean - incumbent
    z = np.divide(out, deviation, out=np.zeros_like(out), where=deviation > 0)
    return np.where(deviation > 0, out * ndtr(z) + deviation * np.exp(-0.5*z**2)/np.sqrt(2*np.pi),
                    np.maximum(out, 0))


def replay(item, property_values):
    if "eligible" not in item:
        raise ValueError("missing archived diagnostic")
    eligible = np.array(item["eligible"], dtype=int)
    history = item["history"]
    if (len(history) != item["checkpoint"] or len(set(history)) != len(history)
            or not np.array_equal(eligible, np.array(sorted(set(range(len(property_values))) - set(history))))):
        raise ValueError("eligible rows or observed history differ")
    incumbent = item["incumbent"]
    if incumbent != property_values[history].max():
        raise ValueError("archived incumbent differs")
    previous = []
    for label in ("predicted", "oracle"):
        logged = item[label]
        mean, deviation, scores = (np.asarray(logged[key], dtype=float) for key in ("mean", "std", "ei"))
        if (not all(a.shape == eligible.shape and np.isfinite(a).all() for a in (mean, deviation, scores))
                or np.any(deviation < 0)):
            raise ValueError("forecast arrays are invalid")
        ei = expected_improvement(mean, deviation, incumbent)
        if not np.allclose(ei, scores, rtol=1e-12, atol=1e-12) or eligible[np.argmax(ei)] != logged["candidate"]:
            raise ValueError(f"{label} EI or archived selected candidate differs")
        previous.append((mean, deviation))
    (pmean, pstd), (omean, ostd) = previous
    forecasts = ((pmean,pstd),(omean,pstd),(pmean,ostd),(omean,ostd))
    selected = {name: int(eligible[np.argmax(expected_improvement(mean, std, incumbent))])
                for name,(mean,std) in zip(ARMS,forecasts,strict=True)}
    gain = {name: float(max(0.0, property_values[index] - incumbent)) for name,index in selected.items()}
    return {"selected": selected, "selected_property": {name: float(property_values[index])
                                                         for name,index in selected.items()},
            "gain": gain, "beat": {name: int(value > 0) for name,value in gain.items()},
            "at_optimum": int(incumbent == property_values.max()),
            "contrasts": {name: sum(sign*gain[key] for key,sign in formula.items())
                          for name,formula in CONTRASTS.items()}}


def main():
    request, response = map(Path, sys.argv[1:])
    args = json.loads(request.read_text(encoding="utf-8"))
    start = args["inputs"]["start"]
    if args["schema_version"] != 1 or type(start) is not int or not 0 <= start < 12:
        raise ValueError("Invalid replay index.")
    payload = json.loads(gzip.decompress(INPUT.read_bytes()))
    by_library = {name: np.asarray(values) for name,values in
                  zip(payload["library_order"],payload["outcomes"],strict=True)}
    block = payload["blocks"][start]
    if block["start"] != start:
        raise ValueError("Unexpected replay start.")
    rows = []
    for item in block["records"]:
        row = {key:item[key] for key in ("library","method","seed","checkpoint")}
        try:
            row.update(replay(item, by_library[row["library"]]))
            row["scored"] = True
        except ValueError as error:
            row.update(scored=False, error=str(error))
        rows.append(row)
    count = sum(row["scored"] for row in rows)
    response.write_text(json.dumps({"measurement_id":args["measurement_id"],"start":start,"records":rows,
                                    "source":block["source"],"observations":{"verified_histories":count,
                                    "excluded_histories":len(rows)-count,"new_acquisitions":0}},
                                   allow_nan=False)+"\n",encoding="utf-8")


if __name__ == "__main__":
    main()
