# Held-out cross-modal PIMA diagnostic

## Question

Does the existing composition view predict unseen XRD, and how well do the property predictions and their GP uncertainty behave on the same unseen compositions?

## Methods

Use all 96 archived composition-only histories over eight opened Synthetic D development libraries. At 10, 20, 30, 40, and 59 observed rows, fit the frozen paired PIMA, masked PIMA, and PCA-plus-ridge models using the same prefix, seeds, and preprocessing as P4 #12. Seal predictions on all remaining candidates before evaluator scoring. Only candidate composition is available at prediction time. Require exact candidate-ID parity with all 1,440 archived greedy decisions and reproduce the saved GP means and standard deviations at all 2,880 greedy and EI candidate references from P4 #15 using absolute and relative tolerances of 1e-12. The original fit parameters and other candidate predictions were not archived. Reuse the checksum-verified original worker code, inputs, fitting routine, seeds, and one-thread Locust environment.

- Paired PIMA XRD: pass the raw composition latent through the frozen XRD decoder and undo the prefix-only spectral standardization.
- PCA plus ridge XRD: predict spectral coordinates from composition, undo feature scaling, and invert the prefix PCA projection. PCA uses the original first two singular vectors of the centered observed spectra. Use the prefix mean if the second singular value is at most 1e-10 times the larger of one and the first singular value, matching the frozen fallback.
- Evaluator-only XRD reference: pass the held-out true spectrum through the fitted XRD encoder and decoder to distinguish the spectral branch's reconstruction capability from cross-modal prediction. It never feeds a property model or recommendation.
- Property prediction: use each frozen model's GP mean and latent-function standard deviation. Masked PIMA predicts property only.

Do not clip or renormalize decoded spectra. The normalized XRD RMSE is the square root of total squared prediction error divided by total squared error from using the prefix mean spectrum. Lower is better and a score of 1 matches the prefix-mean predictor. Use the same denominator for all three reconstructions. Report the matched PCA-minus-PIMA difference as the primary comparison. Report the XRD-only reference separately.

For each property GP, report recovery of the true top decile in the predicted top decile. For n held-out candidates use k = max(1, ceil(n / 10)) in each top list and break ties by candidate ID. Report the random expected recovery k/n and the number of pools where k = n. Also report nominal 90% Gaussian interval coverage, interval width normalized by the library property range, property RMSE on that same scale, and Spearman correlation between GP standard deviation and absolute prediction error. Report undefined error correlations as missing and count their coverage. The Synthetic D property target is deterministic. The GP bands use the same latent-function uncertainty as EI, without adding observation noise.

## Interpretation

Average prefixes within a history, then starts within a library, then give each library equal weight. Report matched differences and descriptive pointwise 95% t intervals across the eight library means. The held-out candidates are unseen by each prefix fit. The eight libraries are reused development libraries.

Judge usefulness against the prefix-mean reference of 1 and competitiveness against the paired PCA comparison. A score below 1 can demonstrate useful structure prediction even if PCA does better. Strong XRD-only reconstruction establishes the benefit of supplying the XRD modality, while leaving composition transfer open. If the composition-to-XRD prediction trails, consider directly training that pathway. If XRD prediction is competitive but ranking is weak, investigate property information in the latent and the GP as distinct hypotheses. Evaluate a sequential acquisition comparison separately if the ranking and uncertainty signal warrant it. This diagnostic needs zero new simulated acquisitions and zero physical measurements. It seals 480 held-out prediction sets across 12 factory replay blocks.
