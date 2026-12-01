"""Frozen replay settings and randomization roots."""

START_COUNT = 48
BATCH_SIZE = 4
INITIAL = 10
HORIZON = 60
OLD_ROOT = 387129713
ROOTS = (387129731, 387129763, 387129797, 387129827)
FEATURE_STREAM = 8231
BOOTSTRAP_SEED = 140736
BOOTSTRAP_DRAWS = 20_000
ARMS = ("shuffled", "random")
BASELINES = ("composition", "pca", "shuffled_pca")
