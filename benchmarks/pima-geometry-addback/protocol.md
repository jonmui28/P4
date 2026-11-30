# PIMA raw-composition geometry diagnostic

## Question

Does restoring raw composition distances improve fixed-GP choices after accounting for the overall scale of the learned representation?

## Methods

- Original latent with the fixed RBF GP, separately for paired and masked encoders
- Scale-matched latent with the same fixed RBF GP, separately for each encoder
- A fixed 50:50 raw and scale-matched latent squared distance with the same fixed RBF GP, separately for each encoder
- Raw composition alone with the same fixed RBF GP, shared diagnostic
- Original composition-only surrogate as a separate archived parity control

The ternary input has centered rank two and is already represented in two simplex coordinates. A full versus two-PC comparison would preserve all distances. This test instead restores composition geometry without adding observed variables or retraining the latent. Use the same 96 archived histories and 10, 20, 30, 40, and 59 observed rows. Refit the original paired and masked encoders with their frozen seeds and prefix preprocessing, using the exact checksum-verified original predictor on the same Locust conda environment and with one numerical-library thread. The archived responses contain winning candidate IDs and no fitted weights or standardized coordinates. Reconstruct each fit through the original predictor, intercept its standardized training and query coordinates at the fixed GP call without changing that call, and reuse these exact captured arrays for all transformations. Record SHA-256 of the original coordinate arrays for each prefix. The original ranking is the output of that same GP call and must match its archived choice. The archive cannot independently verify coordinate bytes.

Define raw coordinates exactly as in the archived composition-only surrogate: center on the observed prefix and divide the simplex coordinates by the root mean squared observed pairwise distance, applying the same transform to queries. Multiply latent coordinates by the ratio of raw to latent root mean squared prefix distance. For the combined view concatenate raw and scaled latent coordinates divided by the square root of two. Squared Euclidean distance in this combined view then assigns 50% to each block and retains the same mean squared prefix distance as the scaled latent alone. The scale change is nontrivial because the raw RMS is one while each latent coordinate was standardized separately. Match kernel, property preprocessing, GP noise, greedy candidate selection, and exact tie handling across the experimental views. Use the original composition-only Matérn surrogate only for its separate parity check.

Require parity with all 1,440 archived composition, paired GP and masked GP choices. Score 3,840 sealed offline recommendations if all fits are noncollapsed, including 480 composition parity recommendations. If a latent has exactly zero RMS prefix distance, record the fit and its original choice, omit the unavailable scale-matched and combined guesses, and do not apply the diagnostic gate with incomplete coverage. Zero new simulated acquisitions and zero physical measurements are needed. Full-library true property values are available solely to the evaluator after candidate recommendations are written.

## Analysis and decision

The primary contrast is scale-matched latent regret minus combined regret. The scale-only contrast is original latent regret minus scale-matched regret. Report mean gains as percentage points using the same normalized next-choice regret, average matched differences across starts and checkpoints within each library, then weight the eight libraries equally. Report pointwise descriptive 95% Student t intervals over library means (7 degrees of freedom). Also report the raw fixed GP as a descriptive comparator to each latent.

Use half the verified original deficits as cutoffs (paired 4.617688874735057 points, masked 3.776005639240803 points). A substantial raw-geometry contribution requires the combined versus scale-matched gain to meet or exceed the cutoff and be strictly positive in at least six of eight libraries, in both encoder arms. If scale matching alone meets those criteria in both arms and the raw add-back has nonpositive mean gain in both, favor a fixed-GP input-scale explanation. If both add-back means are nonpositive, the result weighs against this add-back. Partial or arm-specific gains leave a shared explanation unresolved. This replay is diagnostic development evidence and cannot qualify the original recipe for sequential testing.
