"""Replay randomized controls with the same frozen ridge, property GP and EI."""

from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from settings import ARMS, BATCH_SIZE, FEATURE_STREAM, HORIZON, INITIAL, OLD_ROOT, ROOTS, START_COUNT

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
sys.path.insert(0, str(INPUT / "worker"))
from sd_policy import SIMPLEX, Representation, fit_decision, fit_representation

NB_FILE = "Nb_V_Mn_O_bandgap_exact300.npz"
NB_HASH = "ee15f4ae8ca27ed8ce104c7d21b3256fc839c4a2343b6618969d40d266f1ff62"


def archive():
    relative = Path(json.loads((INPUT / "archive-locator.json").read_text())["relative_home_directory"])
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("Invalid measured archive locator.")
    path = Path.home() / relative / NB_FILE
    if sha256(path.read_bytes()).hexdigest() != NB_HASH:
        raise ValueError("Measured archive checksum differs from P4 #32.")
    return np.load(path, allow_pickle=False)


def schedule():
    return json.loads((INPUT / "start-schedule.json").read_text())


def derange(history, root, start):
    count = len(history)
    canonical = np.argsort(history)
    positions = np.arange(count)
    rng = np.random.default_rng(np.random.SeedSequence([root, 0, start, count]))
    permutation = rng.permutation(count)
    while np.any(permutation == positions):
        permutation = rng.permutation(count)
    order = np.empty_like(canonical)
    order[canonical] = canonical[permutation]
    return order


def random_features(history, root, start, scales):
    size = len(history)
    rng = np.random.default_rng(np.random.SeedSequence([root, FEATURE_STREAM, start, size]))
    samples = rng.standard_normal((size, 2))
    centered = samples - samples.mean(axis=0)
    orthogonal, triangular = np.linalg.qr(centered, mode="reduced")
    canonical = np.argsort(history)
    result = np.empty_like(centered)
    result[canonical] = orthogonal * np.sign(np.diag(triangular)) * (np.sqrt(size) * scales)
    covariance = result.T @ result / size
    if not np.allclose(covariance, np.diag(scales**2), rtol=1e-10, atol=1e-16):
        raise ValueError("Random features failed the PCA covariance match.")
    return result


def select_trajectory(x, spectra, y, initial, start, arm, root):
    history = list(initial)
    rows = [{"candidate": candidate, "property": float(y[candidate])} for candidate in history]
    while len(history) < HORIZON:
        scans = spectra[history]
        observed = y[history]
        # The frozen PCA implementation is deterministic and does not use the seed.
        representation, audit, _ = fit_representation("pca", scans, 0)
        if audit["fallback"]:
            raise ValueError("An observed prefix cannot support two PCA components.")
        if arm == "shuffled":
            order = derange(history, root, start)
            features = scans[order]
            feature_audit = {"shuffled_sources": [history[index] for index in order]}
        else:
            scales = representation.encode(scans).std(axis=0)
            features = random_features(history, root, start, scales)
            representation = Representation("pca", np.zeros(2), np.eye(2))
            feature_audit = {"pc_scales": scales.tolist(),
                             "feature_sha256": sha256(features.tobytes()).hexdigest()}
        decision = fit_decision(x, history, observed, features, representation)
        eligible = np.setdiff1d(np.arange(len(x)), history)
        mean, std, ei = decision.score(eligible, float(observed.max()))
        winner = int(np.argmax(ei))
        candidate = int(eligible[winner])
        history.append(candidate)
        rows.append({"candidate": candidate, "property": float(y[candidate]),
                     "mean": float(mean[winner]), "std": float(std[winner]), "ei": float(ei[winner]),
                     "gp_length": decision.properties.length, **feature_audit})
    return rows


def preflight(x, spectra, y, starts):
    expected = json.loads((INPUT / "shuffle-parity.json").read_text())
    actual = select_trajectory(x, spectra, y, starts[0], 0, "shuffled", OLD_ROOT)
    if [row["candidate"] for row in actual] != [row["candidate"] for row in expected]:
        raise ValueError("Original shuffle root did not reproduce the P4 #32 reference trajectory.")
    for new, old in zip(actual[INITIAL:], expected[INITIAL:], strict=True):
        if new["shuffled_sources"] != old["fit"]["shuffle_sources"]:
            raise ValueError("Original shuffle root did not reproduce the P4 #32 spectrum assignments.")
    return HORIZON - INITIAL


def main():
    request_path, response_path = map(Path, sys.argv[1:])
    request = json.loads(request_path.read_text())
    batch = request["inputs"]["batch"]
    if request["schema_version"] != 1 or type(batch) is not int or not 0 <= batch < START_COUNT // BATCH_SIZE:
        raise ValueError("Invalid replay block.")
    starts = schedule()
    with archive() as data, threadpool_limits(limits=1):
        x, scans, y = data["x2"] @ SIMPLEX, data["x1"], data["y"]
        spectra = scans / scans.sum(axis=1, keepdims=True)
        parity = preflight(x, spectra, y, starts) if batch == 0 else 0
        blocks = []
        for start in range(batch * BATCH_SIZE, (batch + 1) * BATCH_SIZE):
            initial = starts[start]
            traces = {str(root): {arm: select_trajectory(x, spectra, y, initial, start, arm, root) for arm in ARMS}
                      for root in ROOTS}
            blocks.append({"start": start, "initial": initial, "traces": traces})
    count = len(blocks) * len(ARMS) * len(ROOTS)
    response = {"measurement_id": request["measurement_id"], "batch": batch, "blocks": blocks, "parity_checks": parity,
                "observations": {"completed_trajectories": count, "archived_slots": count * HORIZON, "physical_measurements": 0}}
    response_path.write_text(json.dumps(response, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
