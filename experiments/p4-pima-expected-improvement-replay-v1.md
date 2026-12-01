# PIMA GP Expected Improvement replay

Does using Gaussian process predictive uncertainty improve PIMA’s next-candidate recommendations?

- [Experiment issue #15](https://github.com/jonmui28/P4/issues/15) · [MLflow results](http://127.0.0.1:5002/#/experiments/5/runs/048d341bba4c4188b5cfde142cdafd73) · [Frozen source](https://github.com/jonmui28/P4/tree/b676f4bdcb29d6b597bef3afa4a7df487e42e7b5/benchmarks/pima-expected-improvement)
- Locust job `177057`
- Started `2026-12-01T05:43:29Z` (UTC)
- Last replay block finished `2026-12-01T05:44:16.856781+00:00` (UTC)
- [Timestamped code archive](0015-20261201T054329Z-p4-pima-expected-improvement-replay-v1-code.zip)

## Design

[Charter](../benchmarks/pima-expected-improvement/campaigns/p4-pima-expected-improvement-replay-v1.json) · [Protocol](../benchmarks/pima-expected-improvement/protocol.md) · [Acquisition code](../benchmarks/pima-expected-improvement/acquisition.py) · [Worker](../benchmarks/pima-expected-improvement/measurement.py) · [Scorer](../benchmarks/pima-expected-improvement/score.py)

Greedy and EI share each fitted model, observed prefix, and candidate pool. EI uses the observed incumbent and the GP predictive mean and standard deviation. The comparison covers paired PIMA, its masked-XRD control, and PCA plus ridge at five checkpoints on 96 archived histories. All 1,440 greedy references matched before scoring. The replay made 2,880 offline recommendations with zero new acquisitions.

## Results

A positive gain means the first named policy had lower normalized next-choice regret. Pointwise 95% intervals use eight equally weighted library means.

| Contrast | Mean gain (pp) | 95% interval (pp) | Positive libraries |
| --- | ---: | ---: | ---: |
| Paired PIMA EI vs. greedy | -13.12 | -19.88 to -6.36 | 0/8 |
| Masked PIMA EI vs. greedy | -16.35 | -20.99 to -11.71 | 0/8 |
| PCA plus ridge EI vs. greedy | -5.63 | -10.91 to -0.34 | 2/8 |
| Paired PIMA EI vs. masked PIMA EI | +1.55 | -1.49 to +4.59 | 5/8 |
| Paired PIMA EI vs. PCA plus ridge EI | -24.22 | -29.84 to -18.61 | 0/8 |

EI changed the choice in 70.6% of paired PIMA comparisons, 75.4% of masked PIMA comparisons, 53.3% of PCA plus ridge comparisons.

A descriptive check of the saved paired PIMA predictions found that 336 of 339 changed choices had higher GP predictive standard deviation than the greedy choice.

## Interpretation and next decision

- No. Expected Improvement (EI) changed paired PIMA’s recommendation in 70.6% of matched choices and increased normalized next-choice regret by 13.12 percentage points on average (descriptive 95% interval for the increase, 6.36 to 19.88). Mean regret increased in all eight libraries and at all five checkpoints.
- The replay isolated the acquisition rule within each model. The protocol used the same 96 archived histories at checkpoints 10, 20, 30, 40 and 59, with each model’s original seeds and preprocessing. Greedy and EI scored the same eligible candidates from the same fitted posterior. All 1,440 greedy controls reproduced the archived choices. Archive truth was used after selection, and all methods used zero new simulated acquisitions and zero physical measurements.
- The immediate cost of EI also appeared with XRD masked. Masked PIMA changed 75.4% of choices and increased regret by 16.35 percentage points (95% interval, 11.71 to 20.99), with increases in all eight libraries. PCA-plus-ridge changed 53.3% of choices and increased regret by 5.63 points on average (0.34 to 10.91).
- With EI held fixed, paired PIMA reduced regret by 1.55 percentage points relative to masked PIMA (95% interval for the reduction, −1.49 to 4.59), with lower regret in five of eight libraries. The advantage from using XRD remains uncertain. Paired PIMA had 24.22 points higher regret than PCA-plus-ridge under EI (18.61 to 29.84), with higher regret in all eight libraries.

Expected Improvement (EI) changed 70.6% of paired PIMA’s choices and increased mean normalized next-choice regret by 13.12 percentage points versus greedy selection (descriptive 95% interval for the increase, 6.36 to 19.88 points). Regret rose in all eight libraries. All 1,440 greedy controls reproduced the archived choices, and each matched comparison used the same fitted posterior. With EI held fixed, paired PIMA’s estimated advantage over masked PIMA was 1.55 points (95% interval, −1.49 to 4.59), leaving the benefit of XRD uncertain. The authorized replay is complete and the remaining measurement budget is zero. A separate sequential study would be warranted if the research question is whether learning from EI’s early choices repays their immediate cost. Starting from matched histories and seeds, each rule would refit after each outcome. Lower cumulative regret for EI at a prespecified equal acquisition budget would support that hypothesis.

This replay measures one-step choices on fixed histories. The cumulative effect of exploration requires a sequential benchmark.
