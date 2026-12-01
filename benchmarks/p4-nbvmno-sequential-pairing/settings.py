"""Frozen design for the measured Nb–V–Mn–O sequential pairing replay."""

LIBRARY_COUNT = 1
START_COUNT = 48
BATCH_SIZE = 4
INITIAL = 10
HORIZON = 60
MODEL_SEED = 100
START_SEED = 761000219
SHUFFLE_SEED = 387129713
BOOTSTRAP_SEED = 140736
BOOTSTRAP_DRAWS = 20_000
ARMS = ("composition", "pca", "shuffled_pca")
CONTRASTS = {
    "intact_over_composition": ("composition", "pca"),
    "intact_over_shuffled": ("shuffled_pca", "pca"),
    "shuffled_over_composition": ("composition", "shuffled_pca"),
}
