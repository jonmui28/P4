"""Reviewed ternary-xrd-v2 evaluator for the six discovery seed blocks."""

import hashlib
from functools import lru_cache

import numpy as np
from scipy.spatial.distance import cdist, pdist

from p4_policy import run_policy

DISCOVERY_SEEDS = tuple(range(1101, 1107))
MODEL_NAMES = ("composition_only", "paired_xrd", "randomized_xrd")
NAMESPACE = "ternary-xrd-v1"


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).digest()


def item(triple):
    return ",".join(str(x) for x in triple)


def draw_digest(seed, stream, value):
    return digest(f"{NAMESPACE}|{seed}|{stream}|{value}")


def phase(seed, stream):
    bits = int(draw_digest(seed, stream, "0").hex()[:13], 16)
    return 2.0 * np.pi * (bits + 0.5) / 2**52


@lru_cache(maxsize=1)
def candidate_library():
    triples = [(i, j, 52-i-j) for i in range(53) for j in range(53-i)]
    selected = sorted(triples, key=lambda t: (digest(f"{NAMESPACE}|library-5201|{item(t)}"), t))[:921]
    ordered = tuple(sorted(selected))
    compositions = np.asarray(ordered, dtype=float) / 52.0
    return ordered, compositions, cdist(compositions, compositions)


def anchor(triples, seed, stream):
    eligible = (i for i, triple in enumerate(triples) if min(triple) >= 8)
    return min(eligible, key=lambda i: (draw_digest(seed, stream, item(triples[i])), triples[i]))


def starting_indices(triples, seed):
    center = min(range(len(triples)), key=lambda i: (sum((3*x-52)**2 for x in triples[i]), triples[i]))
    remaining = (i for i in range(len(triples)) if i != center)
    starts = sorted(remaining, key=lambda i: (draw_digest(seed, "start-order", item(triples[i])), triples[i]))[:5]
    return [center, *starts]


def property_values(compositions, target, seed):
    radius = np.sum((compositions - compositions[target])**2, axis=1) / (2.0 * 0.17**2)
    x1, x2, x3 = compositions.T
    modulation = (0.70 * np.sin(2.0*np.pi*(x1-x2) + phase(seed, "target-phase-1"))
                  + 0.45 * np.sin(2.0*np.pi*(x2-x3) + phase(seed, "target-phase-2")))
    return np.exp(-radius * np.exp(modulation))


def spectra(compositions, spectral_anchor):
    channels = np.arange(89)
    centers = np.array([13, 32, 53, 73])
    peaks = np.exp(-0.5 * ((channels[None, :] - centers[:, None]) / 2.5)**2)
    peaks /= peaks.sum(axis=1, keepdims=True)
    signal = np.exp(-np.sum((compositions - compositions[spectral_anchor])**2, axis=1) / (2.0 * 0.17**2))
    logits = 4.0 * np.column_stack((signal - 0.4, compositions - 1.0/3.0))
    weights = np.exp(logits)
    weights /= weights.sum(axis=1, keepdims=True)
    generated = weights @ peaks
    return generated / np.linalg.norm(generated, axis=1, keepdims=True)


def spectral_profile(values, distances):
    nonself = distances.copy()
    np.fill_diagonal(nonself, np.inf)
    nearest = nonself.argmin(axis=1)
    row_norm = np.linalg.norm(values, axis=1)
    if values.shape != (921, 89) or not np.allclose(row_norm, 1.0, rtol=0, atol=1e-12):
        raise RuntimeError("Spectral geometry differs from the approved evaluator.")
    sv = np.linalg.svd(values - values.mean(axis=0), compute_uv=False, full_matrices=False)
    neighbor_cosine = 1.0 - np.einsum("ij,ij->i", values, values[nearest])
    return {
        "median_nearest_composition_distance": float(np.median(nonself.min(axis=1))),
        "median_nearest_spectral_cosine_distance": float(np.median(neighbor_cosine)),
        "median_all_pair_spectral_cosine_distance": float(np.median(pdist(values, metric="cosine"))),
        "pca_dimensions_90pct": int(np.searchsorted(np.cumsum(sv**2) / np.sum(sv**2), 0.90) + 1),
    }


def run_seed(seed):
    if type(seed) is not int or seed not in DISCOVERY_SEEDS:
        raise ValueError("The simulator only accepts an approved P4 discovery seed.")
    triples, compositions, distances = candidate_library()
    if len(triples) != 921 or not np.allclose(compositions.sum(axis=1), 1.0, rtol=0, atol=1e-12):
        raise RuntimeError("Composition geometry differs from the approved evaluator.")
    target = anchor(triples, seed, "target-anchor")
    control = anchor(triples, seed, "control-anchor")
    values = property_values(compositions, target, seed)
    if values[target] != 1 or np.count_nonzero(values == 1) != 1 or not np.isfinite(values).all():
        raise RuntimeError("The evaluator failed the analytic optimum check.")
    starts = starting_indices(triples, seed)
    arms, profiles = {}, {}
    for arm in MODEL_NAMES:
        use_xrd = arm != "composition_only"
        generated = None
        if use_xrd:
            generated = spectra(compositions, target if arm == "paired_xrd" else control)
            profiles[arm] = spectral_profile(generated, distances)

        def measure(index):
            return float(values[index]), generated[index] if use_xrd else None

        outcome = run_policy(compositions, distances, starts, measure, use_xrd=use_xrd)
        trace = outcome["trajectory"]
        if (len(trace) != 20 or len({row["candidate_index"] for row in trace}) != 20
                or [row["candidate_index"] for row in trace[:6]] != starts):
            raise RuntimeError(f"{arm} did not use the approved distinct acquisition sequence.")
        outcome["mean_adaptive_regret"] = float(np.mean([1.0 - row["best_so_far"] for row in trace[6:]]))
        outcome["final_regret"] = 1.0 - trace[-1]["best_so_far"]
        outcome["best_y"] = trace[-1]["best_so_far"]
        arms[arm] = outcome

    baseline, paired, randomized = (arms[arm]["mean_adaptive_regret"] for arm in MODEL_NAMES)
    return {
        "observations": {
            "baseline_regret": baseline, "paired_regret": paired, "randomized_regret": randomized,
            "paired_benefit": baseline - paired, "randomized_benefit": baseline - randomized,
            "paired_vs_randomized": randomized - paired, "acquisition_slots": 60,
        },
        "arms": arms,
        "spectral_profiles": profiles,
        "invariants": {"generator": "ternary-xrd-v2", "same_property_vector": True,
                       "unique_library_optimum_verified": True, "same_ordered_starts": True},
    }
