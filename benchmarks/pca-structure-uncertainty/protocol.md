# P4 PCA structure uncertainty replay

## Question

On matched Synthetic D histories, does propagating uncertainty about the two XRD PCA scores improve the next choice under expected improvement (EI) when the structure forecast means match kernel ridge?

## Comparison

Use all 192 prefixes at 10 and 20 observations from the 96 archived composition-only histories in eight opened Synthetic D libraries. For both policies, fit the same two-component PCA, RBF kernel ridge feature model, and Matérn-5/2 property GP from observed data only. The property GP trains on raw composition coordinates and the measured PCA scores. Query candidate compositions over the identical eligible pool. Verify the original PCA property forecasts against the archived issue 16 outputs and confirm that the structure GP mean agrees with ridge to numerical tolerance. Select the smallest eligible index on exact ties.

- **Ridge mean.** Evaluate the existing property GP and EI at the two point-predicted PCA scores.
- **Integrated EI.** Give the same property GP a Gaussian distribution for the two candidate PCA scores, keeping the conditional property model and measured incumbent fixed. Use the expected value of conditional EI over that distribution.

## Structure model and uncertainty

Use the exact archived RBF correlation and diagonal ratio of 0.001 on the normalized composition coordinates. With centered targets and matched observation-noise ratio, the GP posterior mean equals kernel ridge under this covariance convention. [Gaussian process prediction equations](https://gaussianprocess.org/gpml/chapters/RW2.pdf) · [GP and kernel ridge equivalence](https://arxiv.org/abs/1807.02582)

Model the pair of normalized PCA scores with a separable covariance. Use the two-dimensional output covariance estimated from observed rows as S = Zᵀ (K + 0.001I)⁻¹ Z / n, where Z contains the centered scores and K is the archived RBF correlation matrix. This is the conditional maximum-likelihood output scale matrix given the frozen input kernel and fixed noise ratio. Multiply the scalar GP posterior latent variance by S to obtain each candidate’s score covariance. The two scores share the same input kernel and measured rows. The output covariance allows correlation without introducing separate composition kernels or changing the means. Treat the sample centering and covariance estimate as plug-in quantities. [Separable multitask GP covariance](https://papers.neurips.cc/paper_files/paper/2007/hash/66368270ffd51418ec58bd793f2d9b1b-Abstract.html)

Compute EI as the expectation of positive improvement over the measured incumbent. Conditional on a score pair, use the frozen property GP’s Gaussian EI. Average these conditional EI values over a deterministic two-dimensional Gauss–Hermite quadrature for each candidate. Use order 25 per dimension for the primary choice and order 15 as a numerical sensitivity check. Retain both selections and report choice agreement and the regret estimate under each order. The higher order defines the primary result in advance. [Expected improvement](https://doi.org/10.1023/A%3A1008306431147) · [Gaussian prediction with uncertain inputs](https://papers.neurips.cc/paper_files/paper/2002/hash/f3ac63c91272f19ce97c7397825cc15f-Abstract.html)

## Scoring and decision

Seal selections and the structure forecasts before scoring. Use the archived candidate properties and XRD only in the evaluator. Primary outcome is paired one-step regret gain, ridge regret minus integrated-EI regret, in percentage points of each library’s full property range. Regret is the gap between the highest eligible true property and the selected candidate’s property. Average paired differences within starts and checkpoints, then equally across the eight library means. Report a descriptive two-sided 95% paired t interval and the separate 10- and 20-observation contrasts. Report fraction of changed choices, gain and harm counts, quadrature sensitivity, and nominal 90% joint structure score coverage against held-out spectra transformed in the observed PCA basis.

An interval wholly above zero supports an improvement on these histories. An interval wholly below zero supports the plug-in baseline on these histories. If the interval spans zero, treat the optimization result as inconclusive. Use quadrature agreement and coverage to qualify the interpretation. A favorable result would motivate separate independent evaluation. The replay requires zero new simulated acquisitions and zero physical measurements.
