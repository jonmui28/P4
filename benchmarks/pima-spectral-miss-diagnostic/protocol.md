# PIMA spectral error and missed top candidates

## Question

At 20 observed compositions, are the top candidates missed by restored PIMA concentrated among candidates with worse PIMA XRD predictions than PCA plus ridge?

## Design

Use all 96 archived 20-observation prefixes from eight opened Synthetic D libraries. Match candidate IDs and the exact measured prefixes. Read the sealed property means and compact spectral forecasts from issues 16 (PCA plus ridge) and 17 (restored PIMA). Reproduce the 6.18-percentage-point PCA recall advantage reported in issue 18. Use the same raw intensity reconstructions and population as the previous scorers. This run fits no models.

For each prefix, compute each candidate's spectral Euclidean error for both models. Normalize each error by the RMS Euclidean error of the observed-prefix mean spectrum on the same eligible pool. Subtract PCA error from PIMA error, so positive values mean PIMA forecasts are worse. Sort this difference with candidate-ID ties and split into three almost equally sized bins before reading held-out properties. Record the minimum, maximum, and sign fraction in each bin. The bin is relative to a prefix and its lower third can still contain candidates whose PIMA forecast is worse.

At scoring, rank the true properties and each sealed property mean descending with candidate-ID ties. The true and predicted top lists each contain ceil(eligible count / 10) entries. Count true top-decile candidates recovered only by PCA and only by PIMA in each spectral-error third. Divide their count difference by the total number of true top-decile candidates in that third within each library to estimate the stratum-specific recall deficit. Also divide by all true top-decile candidates per prefix for the additive contributions. The three contributions sum to the observed recall gap. Record the other model's rank for each exclusive hit and its distance below the top-decile cutoff in percentile points. Summarize median misses and the fraction within five percentile points of the cutoff.

## Interpretation

The primary contrast is PIMA's miss rate for true top-decile candidates with positive excess spectral error minus its miss rate when the excess is nonpositive. Count all true top-decile candidates, including misses shared with PCA. Pool candidate counts within each library separately by error sign. Mark a rate undefined if its denominator is zero. Report error-sign counts and paired library differences. A secondary contrast is the PCA-minus-PIMA recall deficit in the highest excess-XRD-error third minus the deficit in the lowest third. Report each third's contribution to the total gap, library results, and pointwise 95% t intervals across eight equally weighted library means. Report per-prefix scores, matched candidate-level bins, and thresholds. A deficit concentrated in high excess spectral error supports a potential link to XRD prediction. If it occurs even where PIMA's spectral prediction is competitive, examine the property surrogate and local rankings. Binning measures association on the held-out candidates of opened libraries. It does not identify a causal effect or demonstrate full sequential performance.

Budget is 96 offline prefix comparisons with zero refits, zero new acquisitions, and zero physical measurements.
