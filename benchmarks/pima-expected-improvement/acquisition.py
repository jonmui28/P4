"""Expected Improvement for a fixed GP posterior in a maximization problem."""

import numpy as np
from scipy.special import ndtr


def expected_improvement(mean, std, incumbent):
    """Use predictive standard deviation and the best observed property."""
    mean = np.asarray(mean, dtype=float)
    std = np.asarray(std, dtype=float)
    if (mean.shape != std.shape or not np.isfinite(mean).all()
            or not np.isfinite(std).all() or np.any(std < 0) or not np.isfinite(incumbent)):
        raise ValueError("Expected matching finite GP means and nonnegative standard deviations.")

    improvement = mean - incumbent
    with np.errstate(over="ignore"):
        z = np.divide(improvement, std, out=np.zeros_like(improvement), where=std > 0)
        density = np.exp(-0.5 * z**2) / np.sqrt(2 * np.pi)
    ei = improvement * ndtr(z) + std * density
    return np.where(std > 0, np.maximum(ei, 0), np.maximum(improvement, 0))


def select(eligible, scores):
    """Break ties by the smallest eligible candidate ID."""
    if len(eligible) == 0 or np.shape(eligible) != np.shape(scores) or not np.isfinite(scores).all():
        raise ValueError("Expected one finite candidate score per eligible ID.")
    return int(np.min(eligible[scores == np.max(scores)]))
