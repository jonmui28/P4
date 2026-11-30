# Replay protocol

For each development seed, replay the recorded states immediately before observations 7–20. Verify the original starting order, observed values, incumbent and eligible set. Match the recorded baseline choice exactly. Lock all three choices before scoring outcomes from the regenerated archived simulator library. Advance only along the original baseline trajectory. Report pairwise disagreement, seed-equal mean one-step gain contrasts, and uncovered states.

Each factory replay block is one seed. Eight blocks cover up to 112 archived states and 336 frozen rule evaluations, with zero new acquisitions. True candidate spectra are evaluator-only. Keep the earlier calibration gates and holdback scope intact.
This subproject reuses evaluator and policy source bytes pinned by the parent calibration. On the coordinator, run `python prepare_replay.py` with the parent ledger and shared MLflow available to materialize and verify the archived inputs before validating the replay charter.
