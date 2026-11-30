# P4 discovery protocol

The fixed schedule contains six seed blocks on a Locust compute node. Each block evaluates three policies with the same six ordered starting compositions and 14 new acquisitions per policy. Setup and scoring are on the same worker. Charge one slot per simulated acquisition for a total of 360. In the factory ledger, one measurement means one 60-slot block.

Score mean simple regret over steps 7 through 20. The primary aggregate is the mean across seeds of composition-only regret minus paired-XRD regret. Also compare randomized-XRD regret minus paired-XRD regret to assess the role of the shared anchor. The campaign logger shows the maximum block-level benefit for navigation. Interpret the results from the paired six-seed average and the individual paired differences.

The evaluator follows the reviewed ternary-xrd-v2 generator, with a separate deterministic anchor for the XRD control. Paired and randomized policies share every model setting. The composition-only baseline runs once per seed and receives only composition and property. The holdback is a separate experiment. The earlier 0.03 screen is recorded as exploratory context.
