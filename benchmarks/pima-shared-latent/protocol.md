# PIMA-inspired shared-latent replay

## Question

Does aligning the composition encoder with acquired XRD improve greedy next-candidate choices versus a matched encoder without XRD and versus PCA plus ridge?

## Design

Reuse only the 96 composition-only histories from [P4 experiment 11](../../experiments/0011-p4-synthetic-d-sequential-pairing-v1.md). Archive staging verifies the source and dataset hashes, every response checksum, every starting design, and observed properties. Use the first 10, 20, 30, 40, and 59 observations on each history for every arm. The recommendation leaves the archived prefix unchanged. Libraries are development evidence because their prior results motivated this design.

Train a two-dimensional composition representation using an eight-unit tanh encoder and a linear property head. The paired arm also fits a linear spectral encoder and decoder. Minimize equally weighted mean squared property error, mean squared spectral reconstruction error, and mean squared composition-to-XRD latent discrepancy, plus a 0.001 squared-weight penalty. Standardize vectors using the history prefix. Refit for 200 full-batch Adam steps at 0.01, using float64 and Glorot initialization. Match the initialization seed for shared parameters across the paired and masked arms, and keep the seed fixed for all checkpoints of a history. The masked arm uses the same composition encoder and property head, with both XRD losses and inactive weights excluded.

Fit a fixed RBF GP on each learned composition view using unit length and signal variance, and noise variance 0.01 after standardization. Use only composition to encode eligible candidates. Refit both archived baseline surrogates on the same prefix, including the intact PCA plus ridge predictor with observed XRD. Select the largest predictive mean for every arm, breaking exact ties by candidate ID. This replay compares next-choice rankings under a common greedy rule. Shuffle and acquisition uncertainty are separate questions.

Offline scoring uses the actual property values of eligible candidates only after recommendations are recorded. The primary endpoint is next-choice regret relative to the best remaining candidate, divided by the full-library property range and reported in percentage points. Average over checkpoints and starts within libraries, then weight libraries equally. Report library estimates and descriptive Student t intervals on library means. Advance toward independent sequential confirmation only if the paired encoder's gain is at least one percentage point and positive in at least six of eight libraries against both the masked encoder and PCA plus ridge.

## Accounting

Run 12 matched-start blocks on Locust, comprising 1,920 offline recommendations. Reuse 5,664 archived rows before accounting for overlap across histories, and count each recommendation separately from archive reads. The replay uses zero new simulated acquisitions and zero physical measurements.
