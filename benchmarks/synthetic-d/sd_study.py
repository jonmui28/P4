"""Run one matched Synthetic D start block and score fixed-history diagnostics."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.spatial.distance import cdist
from scipy.stats import rankdata

from sd_policy import SIMPLEX, fit_decision, fit_representation, rms

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input/synthetic-d.npz"
ORACLE = ROOT / "runs/input/oracle-structure.npz"
START_DESIGNS = ROOT / "starts.json"
STARTS = tuple(range(12))
MODEL_SEEDS = (100, 101)
ARMS = ("composition", "pca", "nmf")
INITIAL = 10
HORIZON = 60
CHECKPOINTS = (10, 19, 39, 59)
MARGIN = 0.01


@dataclass
class Library:
    x: np.ndarray
    scans: np.ndarray
    y: np.ndarray

    def regret(self, best):
        return float((self.y.max() - best) / np.ptp(self.y))


def read_library(path=INPUT):
    with np.load(path, allow_pickle=False) as data:
        fractions = data["x2"]
        scans = data["x1"]
        y = data["y"]
        q = data["q"]
    if (fractions.shape != (177, 3) or scans.shape != (177, 281) or y.shape != (177,)
            or q.shape != (281,) or not all(np.isfinite(v).all() for v in (fractions, scans, y, q))
            or np.any(fractions < 0) or not np.allclose(fractions.sum(axis=1), 1)
            or len(np.unique(fractions, axis=0)) != 177 or np.any(scans < 0)
            or not np.allclose(scans.sum(axis=1), 1) or np.ptp(y) <= 0 or np.any(np.diff(q) <= 0)):
        raise ValueError("Synthetic D archive arrays do not match the benchmark contract.")
    return Library(fractions @ SIMPLEX, scans, y)


def starting_indices(composition, start_id):
    rng = np.random.default_rng(np.random.SeedSequence([20261130, start_id]))
    distances = cdist(composition, composition, "sqeuclidean")
    selected = [int(rng.integers(len(composition)))]
    while len(selected) < INITIAL:
        nearest = distances[selected].min(axis=0)
        nearest[selected] = -1
        ties = np.flatnonzero(np.isclose(nearest, nearest.max(), rtol=0, atol=1e-14))
        selected.append(int(rng.choice(ties)))
    return selected


def fit_seed(start_id, model_seed, completed, purpose):
    return np.random.SeedSequence([20261130, start_id, model_seed, completed, purpose])


def available(library, history):
    mask = np.ones(len(library.y), dtype=bool)
    mask[history] = False
    return np.flatnonzero(mask)


def trajectory(library, initial, start_id, method, model_seed, *, horizon=HORIZON):
    history = list(initial)
    basis = None
    rows = []
    best = -np.inf

    def record(index, prediction=None, fit=None):
        nonlocal best
        y = float(library.y[index])
        best = max(best, y)
        rows.append({"candidate": index, "property": y, "best": best,
                     "regret": library.regret(best), "prediction": prediction, "fit": fit})

    for index in history:
        record(index)
    while len(history) < horizon:
        eligible = available(library, history)
        model, audit = None, None
        if method != "composition":
            measured_scans = library.scans[history]
            model, audit, _ = fit_representation(
                method, measured_scans, fit_seed(start_id, model_seed, len(history), 1), basis)
            if method == "nmf" and model.basis is not None:
                basis = model.basis
            decision = fit_decision(library.x, history, library.y[history], measured_scans, model)
        else:
            decision = fit_decision(library.x, history, library.y[history])
        mu, std, ei = decision.score(eligible, best)
        position = int(np.argmax(ei))
        index = int(eligible[position])
        history.append(index)
        record(index, {"mean": float(mu[position]), "std": float(std[position]),
                       "ei": float(ei[position]), "gp_length": decision.properties.length}, audit)
    return rows


def diagnostics(library, baseline, start_id):
    records = []
    for method, labels in (("pca", MODEL_SEEDS[:1]), ("nmf", MODEL_SEEDS)):
        for model_seed in labels:
            basis = None
            for checkpoint in CHECKPOINTS:
                history = [row["candidate"] for row in baseline[:checkpoint]]
                eligible = available(library, history)
                observed_y = library.y[history]
                observed_scans = library.scans[history]
                representation, audit, alternate = fit_representation(
                    method, observed_scans, fit_seed(start_id, model_seed, checkpoint, 2), basis)
                if method == "nmf" and representation.basis is not None:
                    basis = representation.basis
                main = score_swap(library, history, eligible, observed_y, observed_scans, representation)
                records.append({
                    "method": method, "model_seed": model_seed, "checkpoint": checkpoint, "audit": audit,
                    **main, "alternate_restart": (
                        score_swap(library, history, eligible, observed_y, observed_scans, alternate)
                        if alternate is not None else None
                    ),
                })
    return records


def score_swap(library, history, eligible, observed_y, observed_scans, representation):
    model = fit_decision(library.x, history, observed_y, observed_scans, representation)
    incumbent = float(observed_y.max())
    prediction = model.score(eligible, incumbent)
    oracle_scans = library.scans[eligible]
    oracle = model.score(eligible, incumbent, oracle_scans)
    actual = library.y[eligible]
    ranks = rankdata(-actual)
    top = np.argsort(-actual, kind="stable")[:10]

    def score_arrays(result):
        mu, std, ei = result
        position = int(np.argmax(ei))
        chosen_y = float(actual[position])
        forecast_ranks = rankdata(mu)
        corr = (float(np.corrcoef(forecast_ranks, ranks)[0, 1])
                if np.ptp(forecast_ranks) and np.ptp(ranks) else None)
        return {
            "candidate": int(eligible[position]), "rank": float(ranks[position]), "property": chosen_y,
            "one_step_regret": float((actual.max() - chosen_y) / np.ptp(library.y)),
            "immediate_gain": max(0.0, chosen_y - incumbent),
            "rmse": rms(mu - actual), "top10_rmse": rms((mu - actual)[top]),
            "property_rank_correlation": -corr if corr is not None else None,
            "mean": mu.tolist(), "std": std.tolist(), "ei": ei.tolist(),
        }

    forecast = model.features.predict(model.composition[eligible])
    target = model.features.observed(oracle_scans)
    return {"eligible": eligible.tolist(), "feature_rmse": rms(forecast - target),
            "predicted": score_arrays(prediction), "oracle": score_arrays(oracle)}


def statistics(rows):
    regrets = [row["regret"] for row in rows[INITIAL:]]
    return {"auc": float(np.mean(regrets)), "early_auc": float(np.mean(regrets[:10])),
            "final_regret": regrets[-1], "hit": int(regrets[-1] == 0)}


def evaluate_block(library, start_id, initial):
    if initial != starting_indices(library.x, start_id):
        raise ValueError(f"The frozen ordered initialization for start {start_id} differs from the design.")
    trajectories = []
    for method in ARMS:
        labels = MODEL_SEEDS if method == "nmf" else MODEL_SEEDS[:1]
        for seed in labels:
            rows = trajectory(library, initial, start_id, method, seed)
            trajectories.append({"arm": method, "model_seeds": [seed] if method == "nmf" else list(MODEL_SEEDS),
                                 "statistics": statistics(rows), "rows": rows})
    baseline = trajectories[0]
    pca = trajectories[1]
    mean_nmf = float(np.mean([entry["statistics"]["auc"] for entry in trajectories[2:]]))
    seen = sorted({row["candidate"] for item in trajectories for row in item["rows"]})
    swaps = diagnostics(library, baseline["rows"], start_id)
    return {
        "start_id": start_id, "initial": initial, "archive_rows": seen, "trajectories": trajectories,
        "diagnostics": swaps, "observations": {
            "nmf_vs_pca": pca["statistics"]["auc"] - mean_nmf,
            "pca_vs_composition": baseline["statistics"]["auc"] - pca["statistics"]["auc"],
            "nmf_vs_composition": baseline["statistics"]["auc"] - mean_nmf,
            "scheduled_slots": len(ARMS) * len(MODEL_SEEDS) * HORIZON,
            "computed_slots": len(trajectories) * HORIZON,
            "oracle_swaps": len(swaps), "physical_measurements": 0,
        },
    }
