# P4 experiment #32 · Sequential XRD pairing on Nb–V–Mn–O

Two-PC PCA plus fixed ridge again reached the archived optimum faster than composition-only BO. The shuffled-XRD control reached it faster still. The experiment supports a repeatable time-to-target advantage for the intact policy on this library. It does not support attributing that advantage to correct composition–spectrum pairing.

- Locust Slurm job 178211. The first replay block started on 2026-12-01 at 23:00:50 UTC. The last block completed at 23:01:29 UTC.
- 48 fresh matched starts, 144 trajectories, and 8,640 archived slots. Zero new physical or simulated observations.
- [GitHub issue #32](https://github.com/jonmui28/P4/issues/32) · [MLflow results](http://127.0.0.1:5002/#/experiments/5/runs/925f29e08d834dd1a501a4b8dc611436) · [Timestamped code archive](0032-20261201T230050Z-p4-nbvmno-sequential-pairing-v1-code.zip) · [Frozen source](https://github.com/jonmui28/P4/tree/17577d230622bad38659f6f9f8b35027d219117a/benchmarks/p4-nbvmno-sequential-pairing)

## Hypothesis and design

Experiment #27 found that PCA plus fixed RBF ridge reached the measured Nb–V–Mn–O archive optimum faster than composition-only BO. This replay asks whether that advantage repeats on fresh starts and depends on correctly associating observed spectra with compositions. It combines the original measured policies with the whole-spectrum shuffle control from Synthetic D experiment #11.

Construct 48 new ten-specimen maximin starting sets using composition alone. Exclude every previous #27 set irrespective of order. Share the ordered initial observations across composition-only, intact two-PC PCA plus fixed RBF ridge, and shuffled two-PC PCA plus fixed ridge. Let each policy then make 50 adaptive choices using its own observations. Both XRD arms predict the query scores from composition. The shuffled arm deranges only its own observed spectra at each update, leaving composition–property pairs intact. The scorer checks the exact shuffled source IDs and confirms that each arm's 60 observations match the archive.

The primary endpoint is mean evaluations to the exact archived optimum, restricted to 60. A miss is charged 60 and an initialization hit counts at 10. Report the hit fraction separately because a hit at 60 also counts as 60 on the primary endpoint. Secondary outcomes are mean best-so-far regret over evaluations 11–60 and terminal regret, in percentage points of the full archived property range. Report pointwise 95% intervals using 20,000 paired bootstrap resamples of whole starts. The evidence rule requires positive lower bounds against both controls on time to the optimum.

[Protocol](../benchmarks/p4-nbvmno-sequential-pairing/protocol.md) · [Executable charter](../benchmarks/p4-nbvmno-sequential-pairing/campaigns/p4-nbvmno-sequential-pairing-v1.json) · [Measured sequential replay #27](0027-p4-experimental-structure-replay-v1.md) · [Synthetic D pairing replay #11](0011-p4-synthetic-d-sequential-pairing-v1.md)

## Verification and results

The two original policies reproduced the first adaptive decision on all 24 earlier starts, for 48 checks. The scorer confirmed that the 48 new starting sets were distinct and excluded the sets in #27. It verified all 2,400 spectrum derangements. The archive optimum was 2.42159 eV at a single candidate. None of the 48 starts included it. The recorded budget includes 1,440 initial and 7,200 adaptive slots.

| Policy | Exact hits by 60 | Restricted mean evaluations to optimum | Mean trajectory regret | Terminal regret |
| --- | ---: | ---: | ---: | ---: |
| Composition only | 17/48 | 52.85 | 18.15 | 8.89 |
| Correctly paired XRD | 26/48 | 45.81 | 18.20 | 9.09 |
| Shuffled XRD | 39/48 | 38.98 | 13.97 | 5.54 |

Positive gains favor the first named policy. The first two columns below are in evaluations and percentage points of hit probability, respectively. Regret gains are in percentage points of the property range. Intervals are paired 95% bootstrap intervals conditional on this archive and start scheme.

| Contrast | Evaluations saved | Hit-rate gain | Mean trajectory regret gain | Terminal regret gain |
| --- | ---: | ---: | ---: | ---: |
| Intact over composition only | +7.04 [+1.21, +13.17] | +18.75 [0.00, +37.50] | −0.05 [−3.78, +3.73] | −0.21 [−5.17, +4.77] |
| Intact over shuffled | −6.83 [−13.06, −0.58] | −27.08 [−43.75, −10.42] | −4.24 [−8.74, +0.08] | −3.56 [−8.11, +1.13] |
| Shuffled over composition only | +13.88 [+8.00, +19.69] | +45.83 [+25.00, +66.67] | +4.19 [+0.34, +8.28] | +3.35 [−2.40, +8.88] |

## Interpretation and next step

The intact policy passed the time-to-target comparison with composition-only, but the pairing criterion failed because shuffled XRD had the better time to target. The intact policy's average trajectory regret was similar to the composition-only arm. Its main repeated advantage on this pool concerns finding the one exact optimum sooner within the budget. On Synthetic D, intact pairing previously beat the same shuffle procedure on trajectory regret. The two results concern different data and endpoints.

The shuffle changes the predictor's training pairs and the property GP's XRD inputs together. It can also change which compositions a policy visits. These results leave the mechanism and its sensitivity to the shuffle seed unresolved. Inference is conditional on one measured pool and one prespecified shuffle scheme, with a different draw for every start and update. An independent physical library would be needed to establish transfer.

The factory results analyst and next-step proposer recommend keeping the same starts and baselines, repeating the shuffle under several prespecified random seeds, and adding a control with two synthetic features independent of composition and the property and scaled to match the observed PCA scores. Pass those features through the same ridge and property-GP stages. Report variation across shuffle seeds separately from variation across starts. This would test whether the advantage is repeatable and whether added features without the physical pairing can reproduce it. That follow-up remains a proposal. The factory analysis and decision are linked to the results in MLflow under `factory_follow_up`.
