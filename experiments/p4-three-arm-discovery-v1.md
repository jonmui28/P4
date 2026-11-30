# P4 three-arm discovery

Run `p4-three-arm-discovery-v1` on Locust tested composition-only BO, paired-XRD BO, and randomized-XRD BO. Both XRD arms used the same scoring policy. The randomized arm drew its structural anchor independently. All three arms shared the same property vector and six ordered starts within each seed, followed by 14 adaptive choices. The six seeds used 360 simulated acquisition slots.

| Arm | Mean adaptive simple regret | Exact optima found |
| --- | ---: | ---: |
| Composition-only | 0.04835 | 6/6 |
| Paired XRD | 0.08998 | 5/6 |
| Randomized XRD | 0.06628 | 6/6 |

Lower regret is better. Paired XRD trailed composition-only on all six seeds and randomized XRD on five. The provisional discovery screen did not qualify the arm for holdback. The reviewed next step is an offline matched-history replay using true and predicted spectra to diagnose the effect of spectral prediction. It requires zero new acquisitions and separate approval.

[Charter](../campaigns/p4-three-arm-discovery-v1.json) · [Experiment issue](https://github.com/jonmui28/P4/issues/1) · [MLflow scoring run](http://127.0.0.1:5002/#/experiments/5/runs/c6972ea4fd684f2d89e6ab6900e25ff9)
