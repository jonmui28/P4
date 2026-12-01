# Restored PIMA early XRD attribution

## Question

Does measured XRD contribute to the restored PIMA ranking at ten and twenty measured compositions under matched model capacity?

## Design

Use the exact 96 archived composition-only histories from P4 issue 17 across eight opened Synthetic D development libraries. Score just the prefixes at 10 and 20 observations. Hold the observed prefix, eligible IDs, historical PIMA initialization stream, property standardization, MAP priors, and GP restart budget fixed. The frozen arms are composition-only MAP GP, composition plus the two-dimensional masked PIMA latent, composition plus the paired PIMA latent, and PCA plus ridge. The masked fit uses the archived historical control mode `pima_x2_control`. That mode masks XRD modules and losses and retains the same initialization of the shared composition encoder and decoders. Its GP has the same composition and latent blocks as paired PIMA. The composition-only MAP GP uses the same numerical fitter with the latent block absent.

Reuse exact, checksum-verified paired PIMA and PCA predictions from issue 17 on the same numerical inputs. Refit only composition and masked PIMA. The worker seals all prediction vectors and acquisition choices before scoring them against held-out properties. The PIMA restarts equal the restored configuration and seeded streams. PCA plus ridge is the practical reference with its original fitting procedure. Reuse sealed XRD error for paired PIMA and PCA plus ridge since the other arms do not predict spectra.

## Decision

Primary endpoint is true top-decile recall, averaged equally across the two checkpoints, then twelve starts, then eight libraries. Report paired library-level effects and pointwise two-sided 95% t intervals. For escalation to a sequential comparison require the lower bound for paired minus masked recall above zero, positive means in at least six libraries, and a paired minus PCA lower bound at least -2 percentage points. The two-point early ranking tolerance is a planning convention for this synthetic test. Report range-normalized property RMSE, nominal 90% coverage and width, the uncertainty-to-absolute-error correlation, and both greedy and EI next-choice regret as secondary metrics.

This diagnostic tests fixed-history predictions on 192 matched prefixes, with zero new measurements. A missed escalation criterion leaves independent retrospective diagnostics available.
