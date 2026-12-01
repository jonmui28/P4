"""Score frozen GP posteriors and choose candidates without query property labels."""

from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits


ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
sys.path.insert(0, str(INPUT / "worker"))
from ei_reference import reference_ei
from sd_policy import PropertyModel, Representation


MODELS = ("shared", "separate")
RULES = ("mean", "ei", "swapped_ei")
NB_FILENAME = "Nb_V_Mn_O_bandgap_exact300.npz"
NB_HASH = "ee15f4ae8ca27ed8ce104c7d21b3256fc839c4a2343b6618969d40d266f1ff62"


def measured_archive():
    locator = json.loads((INPUT / "archive-locator.json").read_text())
    relative = Path(locator["relative_home_directory"])
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("Invalid measured archive locator.")
    path = Path.home() / relative / NB_FILENAME
    if sha256(path.read_bytes()).hexdigest() != NB_HASH:
        raise ValueError("Nb–V–Mn–O archive checksum differs.")
    return np.load(path, allow_pickle=False)


def seal(prefix, spectra):
    eligible = np.asarray(prefix["eligible"])
    if not np.array_equal(eligible, np.setdiff1d(np.arange(len(spectra)), prefix["history"])):
        raise ValueError("Saved candidate set differs from the eligible pool.")
    representation = prefix["pca"]
    if representation["method"] != "pca" or len(representation["basis"]) != 2:
        raise ValueError("Expected the saved two-component PCA basis.")
    encoding = Representation("pca", np.asarray(representation["origin"]), np.asarray(representation["basis"]))
    scores = (encoding.encode(spectra[eligible]) - prefix["pca_location"]) / prefix["pca_scale"]
    query = np.asarray(prefix["composition"])
    incumbent = prefix["incumbent"]
    ratios = {"shared": 1, "separate": prefix["ratio"]}
    forecasts = {}
    for name in MODELS:
        fields = prefix["models"][name]
        model = PropertyModel(**{key: np.asarray(value) if isinstance(value, list) else value
                                 for key, value in fields.items()})
        scale = np.sqrt(ratios[name])
        mean, std, ei = model.acquisition(np.column_stack((query * scale, scores / scale)), incumbent)
        if not np.allclose(ei, reference_ei({"mean": mean, "std": std}, incumbent), atol=1e-12, rtol=0):
            raise ValueError("Native expected improvement does not reproduce under the swap formula.")
        forecasts[name] = {"mean": mean, "std": std, "ei": ei}
    choices = {}
    for name, other in (MODELS, MODELS[::-1]):
        forecast = forecasts[name]
        forecast["swapped_ei"] = reference_ei({"mean": forecast["mean"], "std": forecasts[other]["std"]}, incumbent)
        choices[name] = {rule: int(eligible[np.argmax(forecast[rule])]) for rule in RULES}
    return {"start": prefix["start"], "history": prefix["history"], "eligible": eligible,
            "incumbent": incumbent, "ratio": prefix["ratio"], "forecasts": forecasts, "choices": choices}


def main():
    request_path, response_path = map(Path, sys.argv[1:])
    request = json.loads(request_path.read_text())
    if request["schema_version"] != 1 or request["inputs"] != {"batch": 0}:
        raise ValueError("Invalid archived replay batch.")
    prefixes = json.loads((INPUT / "sealed-prefixes.json").read_text())
    with measured_archive() as archive, threadpool_limits(limits=1):
        scans = archive["x1"]
        normalized = scans / scans.sum(axis=1, keepdims=True)
        results = [seal(prefix, normalized) for prefix in prefixes]
    response = {"measurement_id": request["measurement_id"], "prefixes": results,
                "observations": {"prefixes": len(results), "new_acquisitions": 0, "physical_measurements": 0}}
    response_path.write_text(json.dumps(response, allow_nan=False, default=np.ndarray.tolist) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
