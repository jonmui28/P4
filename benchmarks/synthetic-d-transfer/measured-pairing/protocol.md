# Fixed-history measured-XRD pairing control

Use all 192 matched composition histories at checkpoints 10 and 19. Reproduce each archived intact PCA and NMF forecast and next choice with model seed 100. Verify the composition-only next choice as well.

Fit the spectral representation once on the original ordered set of observed profiles at each history and freeze it across assignments. Refit the two downstream models independently for intact and each shuffled assignment. Both models receive the same shuffled XRD pairing and the original composition–property pairs. The 32 uniform shuffles of whole observed profiles use the first eight SHA-256 digest bytes of the ASCII key `731041/<library>/<start>/<checkpoint>/<replicate>` as a big-endian seed for NumPy. The same permutations are used in both representations. Select each arm's candidate before reading the hidden candidate properties.

The primary outcome is intact minus mean-shuffled realized incumbent-beating gain in archive units. Report the composition-only contrasts, selection changes, and below-optimum sensitivity. Average within each library and checkpoint across starts, then weight cells equally. Resample 12 start blocks jointly with 10,000 draws and seed 731042. Report retained-draw coverage and point estimates omitting singleton cells in the below-optimum sensitivity. Use the positive-interval and intact-versus-composition criteria for pairing support. Estimates and intervals are reported for other outcomes.

The replay performs exactly 12,864 candidate-selection evaluations and acquires zero new observations. It records predictions and gain separately on development and opened holdback as conditional fixed-history diagnostics.
