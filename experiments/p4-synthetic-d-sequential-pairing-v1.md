# Synthetic D sequential XRD pairing

Does correctly paired measured XRD improve the whole Bayesian optimization trajectory on fresh Synthetic D libraries, and does the gain exceed two percentage points of normalized regret?

- Campaign `p4-synthetic-d-sequential-pairing-v1`
- Locust job `176696` with 12 completed matched-start blocks
- [Experiment issue #11](https://github.com/jonmui28/P4/issues/11) · [MLflow runs and summary artifacts](http://127.0.0.1:5002/#/experiments/5/runs/e251c752e86945fbb1f39de17f0951ef) · [Frozen source](https://github.com/jonmui28/P4/tree/13ab5eca18ebfe835e36b4794f54b9be352ddb00/benchmarks/synthetic-d-transfer/sequential-pairing)

## Method

[Charter](../benchmarks/synthetic-d-transfer/sequential-pairing/campaigns/p4-synthetic-d-sequential-pairing-v1.json) · [Protocol](../benchmarks/synthetic-d-transfer/sequential-pairing/protocol.md) · [Fixture staging](../benchmarks/synthetic-d-transfer/sequential-pairing/prepare.py) · [Worker](../benchmarks/synthetic-d-transfer/sequential-pairing/measurement.py) · [Scorer](../benchmarks/synthetic-d-transfer/sequential-pairing/score.py)

The factory designer and reviewer froze the randomized streams, acceptance checks, matching, and decision thresholds before execution. All eight independently seeded libraries passed on their first draw. Each library used 12 ten-candidate maximin starts shared by composition-only BO, two-component PCA with intact XRD, and the same PCA policy with shuffled XRD. Each arm made 50 subsequent choices from its own data.

The shuffled arm deranged only spectra already observed on its own trajectory. It preserved composition–property pairs and used the same XRD acquisition budget as the intact arm. The scorer verified the 4,800 derangements and recalculated all regrets using the evaluator-only library extrema. There were 2,880 initial and 14,400 adaptive simulated slots, with zero physical measurements.

## Results

Gains are comparator regret minus test regret, in percentage points, averaged over adaptive evaluations 11–60. Positive numbers favor the first named policy. The pointwise 95% intervals are based on the eight paired library means.

| Comparison | Mean gain (pp) | 95% interval (pp) |
| --- | ---: | ---: |
| Intact XRD over composition only | +2.51 | +1.34 to +3.69 |
| Intact XRD over shuffled XRD | +7.42 | +3.27 to +11.57 |
| Shuffled XRD over composition only | -4.91 | -8.32 to -1.50 |

| Library | Intact over composition | Intact over shuffled | Shuffled over composition |
| --- | ---: | ---: | ---: |
| fresh-d-01 | +0.81 | +4.40 | -3.59 |
| fresh-d-02 | +2.08 | +4.95 | -2.87 |
| fresh-d-03 | +3.71 | +17.42 | -13.71 |
| fresh-d-04 | +2.00 | +5.48 | -3.47 |
| fresh-d-05 | +4.76 | +10.63 | -5.87 |
| fresh-d-06 | +3.35 | +5.00 | -1.66 |
| fresh-d-07 | +0.71 | +1.77 | -1.06 |
| fresh-d-08 | +2.70 | +9.74 | -7.04 |

## Interpretation and next decision

Intact measured XRD lowered regret compared with composition alone in all eight libraries and outperformed shuffled XRD on complete adaptive runs. The interval for intact versus composition spans the prespecified two-point practical threshold, so the campaign resolves the direction of the pairing effect while leaving practical utility at that threshold unresolved.

Shuffled XRD also performed worse than composition alone. The larger intact-versus-shuffled contrast therefore reflects both the gain of intact XRD and the damage of using mispaired spectra. These results apply to the frozen Synthetic D population and this PCA policy. The interval method assumes the mean paired gains across eight library draws are approximately normal.

**Factory next-step recommendation.** A separate precision study would be justified only if resolving whether the mean PCA gain exceeds two points on Synthetic D would change a decision. It would require separate authorization, a prespecified interval-width target, enough independent fresh libraries to meet that target given between-library variation, and matched starts and observation budgets under the frozen policy. This review has no acquisition budget.

The follow-up review was advisory. This record covers the one approved campaign.

## Reproducibility

- Frozen candidate archive: `c946f0a06782fa35c8c3f2a226bcd9aae522e345a9c9b945841dcd40565d7eb6`
- Staged fixture data: `c970612f74a2d47dcc4778d9339da2c593cf06638e5e5c8951ee29da6a418b98`
- Charter: `1596668e928b0c7e4d8143ce02a8050990e2794f08b949112c740ef431b26ea4`
- Scoring summary: `9612fe609d9b6e531c7f9548ecc902e2424ef22a141bc60ae1cc948db7b97c70`
