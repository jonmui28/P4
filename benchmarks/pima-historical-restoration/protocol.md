# PIMA historical-model restoration replay

## Question

Does restoring the earlier PIMA trainer and composition-plus-latent MAP GP reduce held-out XRD prediction error and improve property ranking on the same P4 histories?

## Methods

An exact numerical core from the archived ungated PIMA oracle-ablation runner is used for the restored model. Verify the source cell SHA-256 against the original Locust script. Reuse its two-layer Gaussian encoders, Product-of-Experts training, direct composition-to-XRD supervision, clipped row-max square-root preprocessing with a channel floor, AdamW, 360-epoch and 65-patience settings, and two-block MAP Matérn-1/2 property GP with ten additional restarts. Train and query that GP with standardized composition and the composition-view latent mean, matching the archived ungated pathway. Use ungated conditional EI for its acquisition diagnostic.

Check the first adaptive choice for archived Synthetic D pair IDs 1–12 on the original ten-point start, same property and XRD arrays, recorded seeds, and archived configuration. Report exact ID parity and numerical reproduction of the selected GP mean and standard deviation. This checks the anchored first decision. Full original trajectories may require a separate reproduction study. Interpret P4 comparisons as an adaptation if any anchor choice differs.

Use all eight development libraries and 12 archived starts per library from P4 issue 16. At the prespecified 10, 20, and 59 measured points, fit the restored model on the same prefix and score the identical held-out candidates. The prior P4 and PCA-plus-ridge metrics come from the already archived issue 16 matched-prefix records. Archive prior results before scoring. Only the candidate composition enters the query path. Freeze per-candidate GP mean and standard deviation, greedy and EI IDs, composition latent coordinates, and XRD decoder weights before using held-out targets.

Invert the historical spectral transform for scoring in the same raw, L1-normalized intensity space as issue 16. Undo measured-only channel standardization, truncate negative square-root intensities at zero, square, then normalize each spectrum by its sum. If a decoded row has zero total, use the measured-prefix mean spectrum and count the fallback. The restored pipeline bundles architecture, objective, spectral preprocessing and inverse, and GP changes. This comparison cannot assign any benefit to an individual change.

## Analysis

The primary metric is issue 16's normalized XRD RMSE (lower is better and 1 is the measured mean-spectrum baseline). For each held-out set, report paired error improvements over the P4 pilot and over PCA plus ridge. On the same pools, report true top-decile recall, property GP RMSE scaled by the library range, nominal 90% latent-function interval coverage and width, and Spearman correlation between standard deviation and absolute property error. Greedy and EI next-choice regrets are diagnostic. Equal-weight prefixes within a start, then 12 starts within a library, then eight library means. Report descriptive pointwise 95% t intervals.

This is one archived development diagnostic with 288 forecast sets, 12 historical first-decision checks, zero new acquisitions, and zero physical measurements. Full sequential policy performance and transfer to fresh libraries require separate evidence.
