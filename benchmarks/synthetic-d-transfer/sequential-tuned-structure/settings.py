"""Frozen settings for the four-policy independent validation."""

CAMPAIGN = "p4-synthetic-d-sequential-tuned-structure-v1"
LIBRARY_COUNT = 8
START_COUNT = 12
INITIAL = 10
HORIZON = 60
MODEL_SEED = 100
SEED_DOMAIN = CAMPAIGN + "/frozen-20261201"
START_SEED = 325591771
MARGIN_PP = 2.0
ARMS = ("composition", "pca", "matern_mean", "matern_integrated")
CONTRASTS = {
    "mean_over_composition": ("composition", "matern_mean"),
    "mean_over_fixed": ("pca", "matern_mean"),
    "integrated_over_composition": ("composition", "matern_integrated"),
    "integrated_over_fixed": ("pca", "matern_integrated"),
    "integrated_over_mean": ("matern_mean", "matern_integrated"),
    "fixed_over_composition": ("composition", "pca"),
}
