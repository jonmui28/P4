"""Frozen design constants for the sequential pairing test."""

CAMPAIGN = "p4-synthetic-d-sequential-pairing-v1"
LIBRARY_COUNT = 8
START_COUNT = 12
INITIAL = 10
HORIZON = 60
MODEL_SEED = 100
ARMS = ("composition", "pca", "shuffled_pca")
CONTRASTS = {
    "intact_over_composition": ("composition", "pca"),
    "intact_over_shuffled": ("shuffled_pca", "pca"),
    "shuffled_over_composition": ("composition", "shuffled_pca"),
}
SEED_DOMAIN = CAMPAIGN + "/frozen-20261130"
START_SEED = 47902624
SHUFFLE_SEED = 387129681
MARGIN = 0.02
