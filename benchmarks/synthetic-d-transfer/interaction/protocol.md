# Archived development interaction

Reuse the verified results from the twelve matched starts and all four development cells. Compute the mean normalized best-so-far regret over adaptive evaluations 11–60, averaging the two model seeds within each method and start. Benefit is composition-only regret minus the XRD method's regret.

For each start and each XRD method compute `(benefit(m1,p2) - benefit(m1,p1)) - (benefit(m2,p2) - benefit(m2,p1))`. Report means, paired percentile intervals from 10,000 bootstrap draws of complete starts, and the range of leave-one-start-out means. The inference is conditional on these four development libraries. The analysis uses archived responses and spends zero acquisition slots. Future holdback criteria stay in the transfer design.