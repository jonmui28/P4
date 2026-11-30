"""Compare frozen acquisition choices on verified archived composition-only states."""

import json
from pathlib import Path
import sys

import numpy as np
import scipy
from scipy.linalg import cho_solve
from scipy.spatial.distance import cdist

from p4_benchmark import candidate_library, starting_indices
from p4_latent_band import ARM_NAMES, DEVELOPMENT_SEEDS, field, property_values, spectra_from_field, spectral_basis
from p4_policy import expected_improvement, gp_projection

PAIRS = {
    "paired_vs_composition": ("paired_oracle", "composition_only"),
    "randomized_vs_composition": ("randomized_oracle", "composition_only"),
    "paired_vs_randomized": ("paired_oracle", "randomized_oracle"),
}


def top_choice(distances, acquired, train_y, eligible):
    scale = max(train_y.std(), 1e-8)
    standardized = (train_y-train_y.mean()) / scale
    prediction, cross, factor = gp_projection(distances[:, acquired] / 0.25, acquired, standardized, 1e-6)
    variance = 1.0 - np.einsum("ij,ji->i", cross, cho_solve(factor, cross.T))
    sd = np.sqrt(np.maximum(variance, 0.0))
    ei = expected_improvement(prediction, sd, standardized.max())
    if not np.isfinite(ei[eligible]).all():
        raise ValueError("Nonfinite expected improvement on the eligible candidates.")
    return int(eligible[np.argmax(ei[eligible])])


def recorded_history(seed, block, triples, x):
    rows = block["trajectory"]
    if len(rows) != 20 or [row["step"] for row in rows] != list(range(1, 21)):
        raise ValueError(f"Incomplete record for seed {seed}.")
    ids = [row["candidate_index"] for row in rows]
    if (any(type(i) is not int or not 0 <= i < len(x) for i in ids)
            or len(set(ids)) != 20 or ids[:6] != block["starts"] or ids[:6] != starting_indices(triples, seed)):
        raise ValueError(f"Candidate IDs or ordered starts do not match for seed {seed}.")
    observed = np.asarray([row["y"] for row in rows], dtype=float)
    if (not np.array_equal(x[ids], np.asarray([row["x2"] for row in rows]))
            or not np.isfinite(observed).all()
            or not np.array_equal(np.maximum.accumulate(observed), np.asarray([row["best_so_far"] for row in rows]))):
        raise ValueError(f"Invalid composition or incumbent in recorded seed {seed}.")
    return ids, observed


def run_seed(seed):
    if type(seed) is not int or seed not in DEVELOPMENT_SEEDS:
        raise ValueError("Only the eight recorded development seeds are available.")
    if sys.version_info[:2] != (3, 11):
        raise ValueError("This replay requires the parent Python 3.11 environment.")
    source = Path(__file__).parent / "runs/input/calibration-histories.json"
    archive = json.loads(source.read_text(encoding="utf-8"))
    versions = archive["worker_packages"]
    if np.__version__ != versions["numpy"] or scipy.__version__ != versions["scipy"]:
        raise ValueError("Replay NumPy and SciPy versions must match the calibration.")
    block = archive["blocks"][str(seed)]
    triples, x, distances = candidate_library()
    ids, observed = recorded_history(seed, block, triples, x)
    basis = spectral_basis()
    paired = field(seed, 2)
    randomized = field(seed, 3)
    true_spectra = [spectra_from_field(z, basis) for z in (paired, randomized)]
    arm_distances = [distances, *(np.hypot(distances, 0.5*cdist(spectra, spectra)) for spectra in true_spectra)]

    # Build and lock all choices before materializing any unobserved property values.
    states, gaps = [], []
    for n in range(6, 20):
        acquired = ids[:n]
        eligible = np.setdiff1d(np.arange(len(x)), acquired, assume_unique=True)
        try:
            choices = {arm: top_choice(matrix, acquired, observed[:n], eligible)
                       for arm, matrix in zip(ARM_NAMES, arm_distances, strict=True)}
            if choices["composition_only"] != ids[n]:
                raise ValueError("Composition-only choice differs from the recorded next point.")
        except (ValueError, np.linalg.LinAlgError) as error:
            gaps.append({"step": n+1, "reason": str(error)})
            continue
        states.append({"step": n+1, "acquired_ids": acquired, "eligible_count": len(eligible),
                       "incumbent": float(np.max(observed[:n])), "top_candidate_ids": choices})

    outcome = property_values(x, paired, seed)
    if not np.allclose(outcome[ids], observed, rtol=0, atol=1e-12):
        raise ValueError(f"Reproduced evaluator outcomes differ from the archive for seed {seed}.")
    for row in states:
        outcomes = {arm: float(outcome[index]) for arm, index in row["top_candidate_ids"].items()}
        row["outcomes"] = outcomes
        row["gains"] = {arm: max(0.0, y-row["incumbent"]) for arm, y in outcomes.items()}
    disagreement = {name: sum(row["top_candidate_ids"][a] != row["top_candidate_ids"][b] for row in states)
                    for name, (a,b) in PAIRS.items()}
    means = {arm: float(np.mean([row["gains"][arm] for row in states])) if states else None for arm in ARM_NAMES}
    differences = {name: means[a]-means[b] if states else None for name,(a,b) in PAIRS.items()}
    return {"observations": {
                "verified_states":len(states), "scored_states":len(states), "choice_evaluations":3*len(states),
                "new_acquisitions":0, "missing_states":len(gaps),
            }, "audit": {"seed":seed,"planned_states":14,"disagreement_counts":disagreement,
                         "mean_gains":means,"mean_gain_differences":differences,"gaps":gaps,
                         "parent_mlflow_run_id":block["parent_mlflow_run_id"],
                         "parent_response_sha256":block["parent_response_sha256"]},
            "states":states}
