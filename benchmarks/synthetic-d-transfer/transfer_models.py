"""Phase and objective models for the Synthetic D transfer study."""

from itertools import permutations

import numpy as np
from scipy.interpolate import LinearNDInterpolator
from scipy.stats import spearmanr

SIMPLEX = np.array([[1, 1], [-1, 1], [0, -2]]) / np.sqrt([2, 6])
PAIRS = ((0, 1), (0, 2), (1, 2))
SPLITS = {
    "development": {"phase": (719031, 1849067), "property": (8390939, 11043953)},
    "holdback": {"phase": (3940219, 6077381), "property": (13981231, 16811089)},
}
START_STREAMS = {"development": 19019869, "holdback": 20781977}


class SplitMix64:
    mask = 2**64 - 1

    def __init__(self, seed):
        self.state = seed

    def word(self):
        self.state = (self.state + 0x9E3779B97F4A7C15) & self.mask
        z = self.state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & self.mask
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & self.mask
        return z ^ (z >> 31)

    def uniform(self, low, high):
        return low + (high - low) * ((self.word() >> 11) / 2**53)

    def phase_order(self):
        keys = [self.word() >> 11 for _ in range(3)]
        return sorted(range(3), key=lambda index: (keys[index], index))


def phase_map(x, seed):
    stream = SplitMix64(seed)
    coordinates = x @ SIMPLEX
    severity = stream.uniform(7, 11)
    logits = []
    for vertex in stream.phase_order():
        r, theta, bx, by, amplitude, frequency, angle, offset, local, cx, cy, width = (
            stream.uniform(low, high) for low, high in (
                (0.52, 0.86), (-0.35, 0.35), (-0.10, 0.10), (-0.10, 0.10),
                (0.09, 0.24), (4, 9), (0, 2 * np.pi), (0, 2 * np.pi),
                (-0.25, 0.25), (-0.35, 0.35), (-0.35, 0.35), (0.13, 0.28),
            )
        )
        rotation = np.array([[np.cos(theta), -np.sin(theta)], [np.sin(theta), np.cos(theta)]])
        anchor = r * (rotation @ SIMPLEX[vertex])
        direction = np.array([np.cos(angle), np.sin(angle)])
        logits.append(severity * (
            -squared_distance(coordinates, anchor)
            + coordinates @ np.array([bx, by])
            + amplitude * np.sin(frequency * (coordinates @ direction) + offset)
            + local * np.exp(-squared_distance(coordinates, [cx, cy]) / (2 * width**2))
        ))
    logits = np.column_stack(logits)
    raw = np.exp(logits - logits.max(axis=1, keepdims=True))
    return raw / raw.sum(axis=1, keepdims=True)


def squared_distance(points, target):
    return np.square(points - target).sum(axis=1)


def property_values(x, fractions, seed):
    stream = SplitMix64(seed)
    structure = np.zeros(len(x))
    targets = []
    for phase in stream.phase_order()[:2]:
        peak, balance, height, width = (stream.uniform(low, high) for low, high in (
            (0.45, 0.73), (0.24, 0.76), (0.75, 1.15), (0.10, 0.20),
        ))
        target = np.empty(3)
        target[phase] = peak
        target[[j for j in range(3) if j != phase]] = [(1 - peak) * balance, (1 - peak) * (1 - balance)]
        targets.append(target)
        structure += height * np.exp(-squared_distance(fractions, target) / (2 * width**2))
    beta = stream.uniform(0.22, 0.42)
    linear = np.array([stream.uniform(-1, 1) for _ in range(3)])
    interactions = [stream.uniform(-1, 1) for _ in PAIRS]
    structure += 3 * beta * sum(fractions[:, i] * fractions[:, j] for i, j in PAIRS)
    direct = 0.08 * (x @ linear + 3 * sum(
        coefficient * x[:, i] * x[:, j] for (i, j), coefficient in zip(PAIRS, interactions, strict=True)
    ))
    return structure + direct, structure, direct, targets


def verify_library(library_id, fractions, scans, objective):
    y, structure, direct, targets = objective
    if (not np.isfinite(fractions).all() or not np.isfinite(scans).all() or not np.isfinite(y).all()
            or np.any(fractions < 0) or np.any(scans < 0)
            or not np.allclose(fractions.sum(axis=1), 1, rtol=0, atol=1e-10)
            or not np.allclose(scans.sum(axis=1), 1, rtol=0, atol=1e-10)
            or np.ptp(y) <= 0):
        raise ValueError(f"{library_id} failed the numeric library contract.")
    reasons = []
    if np.any(np.count_nonzero(fractions >= 0.65, axis=0) < 5):
        reasons.append("sparse_phase_coverage")
    if np.count_nonzero(fractions.max(axis=1) <= 0.80) < 12:
        reasons.append("sparse_phase_coexistence")
    if max(np.sqrt(squared_distance(fractions, target).min()) for target in targets) > 0.25:
        reasons.append("unreachable_property_target")
    if structure.std() < 0.05 or structure.std() < 3 * direct.std():
        reasons.append("weak_structural_property_effect")
    if np.ptp(y) < 0.25:
        reasons.append("small_property_range")
    if np.count_nonzero(y >= y.max() - 0.02 * np.ptp(y)) > 35:
        reasons.append("broad_near_optimum")
    return reasons



def translation_geometry(x, lhs, rhs):
    """Minimum symmetric residual across bounded translations with enough overlap."""
    coordinates = x @ SIMPLEX
    steps = np.array([(a, b, -a - b) for a in range(-14, 15) for b in range(-14, 15)]) / 40
    translations = steps[np.linalg.norm(steps, axis=1) <= 0.35] @ SIMPLEX
    left = (lhs - lhs.min()) / np.ptp(lhs)
    right = (rhs - rhs.min()) / np.ptp(rhs)
    right_translated = LinearNDInterpolator(coordinates, right)(coordinates[None, :, :] + translations[:, None, :])
    left_translated = LinearNDInterpolator(coordinates, left)(coordinates[None, :, :] - translations[:, None, :])
    forward = np.count_nonzero(np.isfinite(right_translated), axis=1)
    reverse = np.count_nonzero(np.isfinite(left_translated), axis=1)
    keep = (forward >= 0.7 * len(x)) & (reverse >= 0.7 * len(x))
    forward_loss = np.nansum(np.square(right_translated[keep] - left), axis=1) / forward[keep]
    reverse_loss = np.nansum(np.square(left_translated[keep] - right), axis=1) / reverse[keep]
    return float(np.sqrt(np.min((forward_loss + reverse_loss) / 2)))


def verify_split(x, maps, landscapes):
    failures = []
    first, second = maps
    gap = min(float(np.sqrt(np.mean(np.square(first - second[:, order]).sum(axis=1))))
              for order in permutations(range(3)))
    if gap < 0.10:
        failures.append("similar_phase_maps")
    comparisons = {}
    contrasts = [((0, 0), (0, 1)), ((1, 0), (1, 1)), ((0, 0), (1, 0)), ((0, 1), (1, 1))]
    for left, right in contrasts:
        lhs, rhs = landscapes[left], landscapes[right]
        key = f"map{left[0]+1}-property{left[1]+1}_vs_map{right[0]+1}-property{right[1]+1}"
        correlation = float(spearmanr(lhs, rhs).statistic)
        record = {"spearman": correlation}
        if abs(correlation) > 0.85:
            failures.append(f"similar_property_rankings:{key}")
        if left[0] == right[0]:
            residual = translation_geometry(x, lhs, rhs)
            record["translation_residual"] = residual
            if residual < 0.08:
                failures.append(f"translated_property_surface:{key}")
        comparisons[key] = record
    return {"failures": failures, "phase_gap": gap, "comparisons": comparisons}
