"""Evaluator for the reviewed P4 latent-band development calibration."""

from functools import lru_cache
import sys

import numpy as np
from scipy.spatial.distance import cdist

from p4_benchmark import candidate_library, starting_indices
from p4_policy import gp_projection, run_policy

DEVELOPMENT_SEEDS = tuple(range(260401, 260409))
ARM_NAMES = ("composition_only", "paired_oracle", "randomized_oracle")


def random_stream(seed, channel):
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence([seed, channel])))


@lru_cache(maxsize=1)
def field_factor():
    _, x, distance = candidate_library()
    covariance = np.exp(-distance**2 / (2.0 * 0.26**2))
    covariance.flat[::len(x)+1] += 1e-10
    return np.linalg.cholesky(covariance)


def field(seed, stream):
    factor = field_factor()
    return np.tanh(0.75 * (factor @ random_stream(seed, stream).standard_normal(len(factor))))


def property_values(x, z, seed):
    generator = random_stream(seed, 1)
    peak_product = np.ones(len(x))
    for axis in range(3):
        first, second, weight_draw = generator.random(3)
        u, v = sorted((first, second))
        q = np.array([u, v-u, 1.0-v])
        e = np.full(3, 0.15)
        e[axis] = 0.70
        center = 0.8 * e + 0.2 * q
        weight = 0.75 + 0.25 * weight_draw
        peak = weight * np.exp(-np.sum((x-center)**2, axis=1) / (2.0 * 0.13**2))
        peak_product *= 1.0 - peak
    broad_response = 1.0 - peak_product
    uplift = np.exp(-(z-0.20)**2 / (2.0 * 0.08**2))
    return 0.12 + 0.40 * broad_response + 0.45 * uplift


def spectral_basis():
    channels = np.arange(89)
    background = 0.30 + 0.25 * np.exp(-0.5 * ((channels-23)/5)**2)
    peak = np.exp(-0.5 * ((channels-62)/7)**2)
    return np.column_stack((background, peak))


def spectra_from_field(z, basis):
    raw = basis[:, 0] + (0.25 + 0.15*z[:, None]) * basis[:, 1]
    return raw / np.linalg.norm(raw, axis=1, keepdims=True)


def decode_field(spectra, basis):
    coefficients = np.linalg.lstsq(basis, spectra.T, rcond=None)[0]
    alpha, beta = coefficients
    if not np.isfinite(coefficients).all() or np.any(alpha <= 0):
        raise ValueError("Predicted spectra give a nonpositive or nonfinite decoder coefficient.")
    decoded = (beta / alpha - 0.25) / 0.15
    if not np.isfinite(decoded).all():
        raise ValueError("Predicted spectra give nonfinite latent estimates.")
    return decoded


def predict_band(z, spectra, basis, distances, acquired, values, maximum):
    full_band = np.abs(z-0.20) <= 0.08
    band_fraction = float(full_band.mean())
    contains_maximizer = bool(np.any(full_band & (values == maximum)))
    geometry_passes = 0.02 <= band_fraction <= 0.22 and contains_maximizer
    remaining = np.setdiff1d(np.arange(len(z)), acquired, assume_unique=True)
    truth = z[remaining]
    band = full_band[remaining]
    count = int(band.sum())
    centered_sum_squares = float(np.sum((truth-truth.mean())**2))
    details = {
        "source": "First 12 composition-only acquisitions",
        "acquired_count": len(acquired),
        "held_out_count": len(remaining),
        "held_out_band_count": count,
        "band_fraction": band_fraction,
        "contains_maximizer": contains_maximizer,
        "geometry_passes": geometry_passes,
        "field_r2": None,
        "band_recall": None,
        "prediction_passes": False,
        "passes": False,
    }
    if count == 0 or not np.isfinite(centered_sum_squares) or centered_sum_squares <= 0:
        return {**details, "prediction_failure": "The held-out band is empty or its field variance is invalid."}

    known_spectra = spectra[acquired]
    channel_mean = known_spectra.mean(axis=0)
    predicted, _, _ = gp_projection(distances[:, acquired] / 0.25, acquired,
                                    known_spectra - channel_mean, 1e-4)
    try:
        estimate = decode_field(predicted[remaining] + channel_mean, basis)
    except ValueError as error:
        return {**details, "prediction_failure": str(error)}
    r2 = 1.0 - float(np.sum((truth-estimate)**2)) / centered_sum_squares
    ranked = np.lexsort((remaining, np.abs(estimate-0.20)))
    recall = float(band[ranked[:count]].sum() / count)
    prediction_passes = bool(np.isfinite(r2) and r2 >= 0.65 and recall >= 0.45)
    return {**details, "field_r2": r2 if np.isfinite(r2) else None, "band_recall": recall,
            "prediction_passes": prediction_passes, "passes": geometry_passes and prediction_passes}


def score_arm(x, distances, starts, values, property_min, property_max, oracle_spectra):
    # The retained GP divides its distance input by 0.25. This recovers the
    # reviewed joint distance when supplied with the evaluator's true spectra.
    policy_distances = distances
    if oracle_spectra is not None:
        policy_distances = np.hypot(distances, 0.5 * cdist(oracle_spectra, oracle_spectra))

    def acquire(index):
        return float(values[index]), None

    result = run_policy(x, policy_distances, starts, acquire, use_xrd=False)
    trajectory = result["trajectory"]
    acquired = [row["candidate_index"] for row in trajectory]
    if len(acquired) != 20 or len(set(acquired)) != 20 or acquired[:6] != starts:
        raise ValueError("Calibration arm did not meet the approved 6+14 sequence.")
    value_range = property_max - property_min
    for row in trajectory:
        row["normalized_regret"] = (property_max-row["best_so_far"]) / value_range
        if oracle_spectra is not None:
            row["x1"] = oracle_spectra[row["candidate_index"]].tolist()
    result["coverage"] = {"nearest_acquired_composition_distance_p10_p50_p90":
                          np.quantile(distances[:, acquired].min(axis=1), [0.1, 0.5, 0.9]).tolist()}
    return {
        **result,
        "spectrum_access": "acquired-and-candidate evaluator oracle" if oracle_spectra is not None else "none",
        "mean_trajectory_regret": float(np.mean([row["normalized_regret"] for row in trajectory[6:]])),
        "final_regret": trajectory[-1]["normalized_regret"],
        "first_optimum_step": next((row["step"] for row in trajectory if row["normalized_regret"] == 0), None),
    }


def run_seed(seed):
    if type(seed) is not int or seed not in DEVELOPMENT_SEEDS:
        raise ValueError("Latent-band calibration accepts development seeds 260401 through 260408 only.")
    if sys.version_info[:2] != (3, 11) or np.__version__ != "2.4.6":
        raise ValueError("Calibration requires Python 3.11 and NumPy 2.4.6.")

    triples, x, distances = candidate_library()
    starts = starting_indices(triples, seed)
    if (len(set(triples)) != 921 or x.shape != (921, 3) or np.any(x < 0)
            or not np.allclose(x.sum(axis=1), 1.0, atol=1e-12, rtol=0) or len(set(starts)) != 6):
        raise ValueError(f"Invalid candidate geometry or starting points on seed {seed}.")
    paired = field(seed, 2)
    randomized = field(seed, 3)
    values = property_values(x, paired, seed)
    low, high = float(values.min()), float(values.max())
    if not np.isfinite(values).all() or low < 0.12-1e-12 or high > 0.97+1e-12 or high <= low:
        raise ValueError(f"Invalid property values on seed {seed}.")
    basis = spectral_basis()
    paired_spectra = spectra_from_field(paired, basis)
    randomized_spectra = spectra_from_field(randomized, basis)
    for spectrum in (paired_spectra, randomized_spectra):
        if (spectrum.shape != (921, 89) or not np.isfinite(spectrum).all()
                or not np.allclose(np.linalg.norm(spectrum, axis=1), 1.0, atol=1e-12, rtol=0)):
            raise ValueError(f"Invalid normalized spectra on seed {seed}.")

    arms = {name: score_arm(x, distances, starts, values, low, high, spectral_input)
            for name, spectral_input in zip(ARM_NAMES, (None, paired_spectra, randomized_spectra), strict=True)}
    acquired = [row["candidate_index"] for row in arms["composition_only"]["trajectory"][:12]]
    prediction = predict_band(paired, paired_spectra, basis, distances, acquired, values, high)
    prediction["acquired"] = [{"candidate_index": index, "x1": paired_spectra[index].tolist()}
                              for index in acquired]
    baseline, paired_oracle, randomized_oracle = (
        arms[name]["mean_trajectory_regret"] for name in ARM_NAMES
    )
    return {
        "observations": {
            "composition_regret": baseline, "paired_oracle_regret": paired_oracle,
            "randomized_oracle_regret": randomized_oracle,
            "paired_oracle_benefit": baseline-paired_oracle,
            "paired_vs_randomized": randomized_oracle-paired_oracle,
            "composition_final_regret": arms["composition_only"]["final_regret"],
            "band_prediction_ok": int(prediction["passes"]),
            "acquisition_slots": 60,
            "property_readings": 60,
            "spectral_readings": 52,
        },
        "arms": arms,
        "band_prediction": prediction,
        "evaluator": {"candidate_count": len(x), "property_min": low, "property_max": high,
                      "canonical_optimum_index": int(np.argmax(values)), "start_indices": starts,
                      "maximizer_count": int(np.count_nonzero(values == high)),
                      "matched_properties": True, "learned_xrd_arms": 0, "holdback_slots": 0},
    }
