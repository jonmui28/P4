# Restored PIMA composition-to-XRD loss-weight replay

## Question

Does increasing direct composition-to-XRD supervision improve held-out XRD prediction and early property ranking?

## Matched design

Use the archived P4 composition-only histories from issues 17 and 18, with all 96 starts across eight opened Synthetic D libraries. Use only the prefixes at 10 and 20 observed compositions. Run one treatment by changing `xrd_from_x2` from 1.5 to 3.0 in the verified historical trainer. The archived restored PIMA retains 1.5 and serves as the matched control. Use identical observed data, eligible candidates, initialization seed, spectral preprocessing and inverse, all other loss weights, AdamW schedule, and the same composition-plus-latent MAP GP fitter, priors, and restart budget. Reuse exact, checksum-verified archived control scores. Seal property means, standard deviations, selected IDs, and the compact XRD predictions before held-out scoring. Confirm the same historical numerical environment.

## Scoring and decision

Measure held-out XRD NRMSE in the raw L1-normalized spectrum space and true top-decile property recall. Compute paired differences within each archived prefix. For NRMSE, positive gain means the treatment reduced spectral error. For recall, positive gain means it recovered more top-decile candidates. Equal-weight checkpoints within starts, starts within libraries, and eight library means. Report paired, pointwise descriptive 95% t intervals and both checkpoint means.

Record nominal 90% property-interval coverage, interval width, range-normalized property RMSE, uncertainty-error correlation and one-step regret as diagnostics. Report the prespecified development criteria separately. A supported spectral or ranking improvement requires the lower bound of the corresponding gain over the restored model to exceed zero. Preserve the original issue 18 criteria of positive treatment-minus-masked recall in at least six libraries and a lower bound above zero, plus a treatment-minus-PCA recall lower bound of at least minus two percentage points. Consider a fresh sequential study only if both restoration gains and the inherited criteria pass. This is a one-weight intervention and uses no weight search.

The campaign fits 192 treatment histories using archived inputs. It takes zero new measurements. The eight libraries have already been used in development. A subsequent sequential or fresh-library test requires a separate decision.
