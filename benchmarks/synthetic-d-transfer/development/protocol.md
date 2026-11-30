# Synthetic D development transfer protocol

Use the four qualified attempt-3 libraries from the version 2 fixture manifest. The holdback arrays stay outside this worker bundle.

The 12 ordered starts are derived from composition alone with the design's development seed. Each of the four libraries and all arms share the same ordered starts. Each trajectory begins with ten observations and ends at 60. The model-seed labels are 100 and 101. Composition-only and PCA each reuse their deterministic trajectory across both labels. The Stage 1 numerical worker files are copied byte for byte from the approved benchmark.

The 12 matched-start blocks account for 17,280 scheduled slots and 11,520 computed evaluations after deterministic reuse. The count includes initialization. The study uses zero physical measurements.

The primary outcomes are paired reductions in mean normalized simple regret over adaptive evaluations 11–60 for PCA and NMF versus composition-only. Report individual library results, both sets of factor marginals, and the equal-cell mean. Bootstrap starts jointly across libraries and policies. Uncertainty is conditional on the four crossed development libraries. The NMF versus PCA contrast and zero-acquisition query swaps are separate diagnostics.

The worker sends traces and the aggregate score to shared P4 MLflow. The factory saves an experiment report and publishes the experiment ticket. A holdback run requires a separate reviewed charter.
