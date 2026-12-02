# PIMA spectral error and missed top candidates

At 20 observations, are PIMA property-ranking misses associated with worse XRD forecasts than PCA plus ridge?

- [Experiment issue #20](https://github.com/jonmui28/P4/issues/20) · [MLflow results](http://127.0.0.1:5002/#/experiments/5/runs/4e377a0da2b4471482828c6ee421a0bf) · [Frozen source](https://github.com/jonmui28/P4/tree/39735534e92d97c22fc6834935a87bda0f79312c/benchmarks/pima-spectral-miss-diagnostic)
- Locust job `177123`
- Started `2026-12-01T07:03:47Z` (UTC)
- Last replay block finished `2026-12-01T07:03:58.852243+00:00` (UTC)
- [Timestamped code archive](0020-20261201T070347Z-p4-pima-spectral-miss-diagnostic-v1-code.zip)

## Design

[Charter](../benchmarks/pima-spectral-miss-diagnostic/campaigns/p4-pima-spectral-miss-diagnostic-v1.json) · [Protocol](../benchmarks/pima-spectral-miss-diagnostic/protocol.md) · [Worker](../benchmarks/pima-spectral-miss-diagnostic/historical_worker.py) · [Scorer](../benchmarks/pima-spectral-miss-diagnostic/score.py)

The final replay matched 15,072 sealed candidate forecasts across 96 archived 20-point prefixes. It defined spectral-error bins before reading held-out properties and reproduced the 6.18-point PCA recall advantage. The direct comparison included candidates missed by both models. Of 1,044 true top-decile candidate records with worse PIMA spectral predictions, PIMA missed 587. Of 492 records where PIMA spectral estimates were as good or better, it missed 215. These are repeated candidate records within histories and libraries. Estimates and intervals weight each library equally. There were zero model refits and zero new measurements.

## Results

PIMA miss-rate increase when its spectral error exceeded PCA’s was +11.69 percentage points.

| Metric | Mean | 95% interval |
| --- | ---: | ---: |
| PIMA miss rate with worse XRD (%) | 56.15 | 47.84 to 64.46 |
| PIMA miss rate with equal or better XRD (%) | 44.46 | 33.47 to 55.46 |
| Miss-rate difference (pp) | 11.69 | 0.46 to 22.92 |
| Overall PCA minus PIMA recall (pp) | 6.18 | 1.56 to 10.81 |
| Highest error third contribution (pp) | 6.18 | 2.87 to 9.50 |
| High minus low third deficit rate (pp) | 6.06 | -3.82 to 15.93 |
| Median distance below PIMA cutoff when PCA recovered (percentile points) | 8.72 | 5.57 to 11.87 |

## Interpretation and next decision

- Close the three-experiment series. Correctly paired XRD spectra improved restored PIMA’s top-decile recall over masked and shuffled controls, but PIMA missed the fixed threshold for advancing to a sequential comparison with PCA plus ridge. The final diagnostic found an association between worse spectral forecasts and missed top candidates at 20 observations. All three experiments used zero new acquisitions and zero physical measurements.
- The final comparison used sealed forecasts for the same 96 archived 20-observation prefixes across eight opened Synthetic D libraries, covering 15,072 candidate-prefix records with zero refits. It reproduced the earlier recall scores of 53.97% for PCA plus ridge and 47.79% for restored PIMA. The PCA advantage was 6.18 percentage points, with a descriptive 95% library interval of 1.56 to 10.81.
- Among all true top-decile candidates, including those both models missed, PIMA’s mean library miss rate was 56.15% where its XRD error exceeded PCA’s and 44.46% where its error was equal or lower. The paired difference was +11.69 percentage points (descriptive 95% interval 0.46 to 22.92). Both groups were represented in every library. The pooled counts were 587 misses among 1,044 positive-error records and 215 among 492 nonpositive-error records. The paired differences in library order D-01 through D-08 were +10.57, +18.55, +19.42, +5.99, −0.78, −9.38, +34.38 and +14.77 points.
- The highest third of excess XRD error contributed 6.18 points to PCA’s overall recall advantage (95% interval 2.87 to 9.50). The lowest and middle thirds contributed +0.26 and −0.26 points, respectively. When each third used its own true-top count as the denominator, the high-minus-low recall deficit was +6.06 points (95% interval −3.82 to 15.93). The net gap was concentrated in the highest third, while the size and direction of the difference in within-third rates remain uncertain. Positive excess error occurred in 0%, 13.44% and 83.87% of eligible candidates in the low, middle and high thirds, respectively.
- For true top candidates recovered only by PCA, PIMA’s median miss distance averaged 8.72 percentile points below the cutoff across libraries, and 33.63% fell within five points. For candidates recovered only by PIMA, the corresponding PCA figures were 4.10 points and 62.24%. PIMA’s exclusive misses therefore often extended well below the selection cutoff.
- Across the 10- and 20-observation checkpoints, paired XRD improved recall over masked XRD by 2.20 points (95% interval 0.92 to 3.48), with gains in all eight libraries. It improved recall over shuffled observed spectra by 3.65 points (1.95 to 5.35), with a larger gain at 20 observations than at 10 (+7.20 and +0.10 points). Against PCA, paired PIMA averaged −2.88 points (−6.54 to +0.78). Its lower bound fell below the fixed −2-point advancement threshold.

Close the series. All three authorized experiments are complete, with zero new acquisitions and zero physical measurements. Across the 10- and 20-observation checkpoints, correctly pairing XRD spectra with compositions improved restored PIMA’s top-decile recall by 2.20 percentage points over masking and 3.65 points over shuffling. Against PCA plus ridge, PIMA averaged 2.88 points lower. The lower bound of the descriptive 95% interval was −6.54 points, below the −2-point threshold for advancing to a sequential comparison. Across 96 matched histories at 20 observations, PCA led by 6.18 points. PIMA’s mean miss rate for true top-decile candidates was 56.15% where its spectral error exceeded PCA’s and 44.46% where it matched or beat PCA’s. This association across eight opened synthetic libraries leaves the causal role of spectral error unresolved. Cumulative optimization performance remains unmeasured.

The association is descriptive on eight opened development libraries. The fixed-history results leave the cause of individual misses and full sequential performance open.
