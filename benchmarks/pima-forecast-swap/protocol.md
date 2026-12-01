# P4 property GP mean and uncertainty replay

## Question

Which saved property forecast component explains the higher-weight PIMA model's log-score gain, and does either component improve the next decision under expected improvement?

## Matched design

Compare restored PIMA at XRD reconstruction weight 1.5 with weight 3.0 from experiment 21. Match all 192 sealed forecast sets by library, archived start, observation count and candidate. Use 96 starts across eight opened Synthetic D libraries at 10 and 20 observations. Match the exact input bytes and retain each original run's eligible candidates, realized incumbent and saved property means and latent-function standard deviations in original property units. Form all four combinations of the two means and two standard deviations. The original pairs serve as controls.

For each combination, lock the next candidate under the original expected-improvement calculation with the same observed history and first eligible candidate as the tie break. Check original choices against both archives before final scoring. Evaluate the 768 locked decisions with the archived synthetic truth. No model refits, recalibration, new simulated acquisitions or physical measurements are used.

## Metrics

Primary outcome is paired one-step expected-improvement regret, in percentage points of the full archived library property range. Score Gaussian negative log predictive density (NLPD) overall, in the true top decile and among the remaining candidates. Use the ceiling of 10% of the eligible pool with ascending candidate ID for ties. Weight the two stratum contrasts by their candidate shares within each prefix so their signed contributions sum to the overall contrast. Lower values favor the switch.

At each checkpoint, contrast 3.0 against 1.5 for means at each fixed standard deviation and for standard deviations at each fixed mean. Report the original-pair contrast and the difference between the two fixed-standard-deviation mean contrasts. Verify the original pairs reproduce the previous NLPD and regret scores. Average matched changes across starts within each library, then weight the eight libraries equally. Report descriptive paired pointwise 95% t intervals across library means. Top-decile NLPD is a diagnostic stratified by realized outcomes.

## Decision

A contrast meets the screening rule at a checkpoint when both mean regret and mean top-decile NLPD decrease and both metrics decrease in the same six or more of eight libraries. A component qualifies if its two fixed-background contrasts meet this rule at the same checkpoint. When neither component qualifies, consider the pair if the original weight-3.0 pair passes the same rule against weight 1.5 and against each hybrid at a shared checkpoint. Report both checkpoints individually. A qualifying result supports independent validation on fresh libraries. Otherwise, stop the development of this weight variant. The prior XRD reconstruction and recall criteria still govern advancement to sequential experiments. The component swaps diagnose forecast inputs to expected improvement. Independent validation would be required to infer effects of retraining.
