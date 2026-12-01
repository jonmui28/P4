# Restored PIMA observed-spectrum pairing diagnostic

## Question

Does the early property-ranking gain depend on assigning measured XRD to the correct observed compositions?

## Design

Use the same 192 archived prefixes at 10 and 20 observations from issue 18. Reuse checksum-verified paired, masked, composition-only, and PCA plus ridge scores. For each prefix, fit full PIMA with three reproducible derangements of measured whole spectra. Three draws keep the single-CPU study bounded while covering every prefix. The proposal suggested ten draws. The inference remains conditional on the prespecified shuffle assignments and eight development libraries.

Use a distinct RNG stream keyed by root 814539, library slot, start, prefix size, and draw index. Rejection-sample a permutation with no fixed assignments. Move entire spectra exclusively among the observed compositions. Keep true composition-property pairs intact. Use the same model seed, feature preparation, network, spectral losses, GP structure, MAP priors, and restart budget as correctly paired PIMA. Seal forecasts and assigned source IDs before the evaluator sees held-out values. Verify each draw preserves the multiset of observed spectra and moves every spectrum.

## Analysis

The primary contrast is paired minus shuffled true top-decile property recall, in percentage points. Average the three shuffled fits within each prefix and preserve each draw's comparison separately for sensitivity. Use the shuffled-minus-masked contrast to check whether incorrect pairing imposes a penalty. Report means at both checkpoints, equally weighted library means, and pointwise descriptive 95% library-level t intervals. Also report rank recall and nominal 90% GP coverage for the controls.

A positive pairing contrast accompanied by similar shuffled and masked recall would be consistent with value from correct pairing. When shuffled is below masked, the pairing contrast includes degradation from wrong pairing. Intervals spanning zero leave the direction uncertain. This diagnostic uses 576 shuffled fits, 192 matched prefixes, and zero new acquisitions or physical measurements. The previous sequential gate remains missed.
