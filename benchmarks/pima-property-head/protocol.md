# PIMA downstream property-head diagnostic

## Question

How much of the failed shared-latent replay's deficit came from replacing each encoder's trained property head with a fixed RBF Gaussian process?

## Methods

- Paired encoder with its original fixed RBF GP
- Same paired encoder with its trained linear property head
- Masked encoder with its original fixed RBF GP
- Same masked encoder with its trained linear property head

Refit from scratch with the exact published encoder code, hyperparameters, fixed seeds, and prefix preprocessing from the first replay. Within each paired or masked fit, freeze all learned weights and generate greedy recommendations from the original fixed GP and the already trained linear property head. Use the same 96 composition-only histories at 10, 20, 30, 40, and 59 observations, the same eligible IDs, and the same lowest-ID tie rule. Do not train a new head or tune a weight. The eligible composition inputs are the same for all four arms. No post-prefix spectrum or property enters scoring by either predictor.

Require exact parity with every archived GP choice before using any head contrast. The offline evaluator receives final candidate IDs, then computes normalized regret from sealed property truth and the best eligible candidate. Reuse the 1,920 decision slots on archived prefixes and consume zero new simulated acquisitions and zero physical measurements.

## Analysis and decision

Compute GP regret minus head regret as a percentage of each library's property range, matched within prefix. Average across checkpoints and starts within each library, then weight the eight library means equally. Report pointwise two-sided Student t intervals using the standard error of the eight library means and seven degrees of freedom. These are descriptive of between-library variation in the eight opened development libraries. They do not estimate within-library start uncertainty or confirm transfer to new libraries. Use half the encoder's original mean deficit versus composition-only as the recovery cutoff, computed from the verified first replay at full precision (about 4.62 percentage points for paired and 3.78 for masked).


- Support a substantial GP contribution if both mean recoveries meet or exceed half the corresponding verified full-precision deficit and each encoder has at least six libraries with strictly positive within-library mean GP regret minus head regret.
- Nonpositive mean recoveries for both count against that explanation.
- Partial or arm-specific recovery leaves the shared mechanism unresolved.

The opened development libraries support only a next-choice diagnostic. The first recipe's original gate still governs any claim about sequential advancement.
