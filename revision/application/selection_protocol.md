# Locked design for a limited-budget inspection of time windows

This analysis was defined during manuscript revision. The preceding CollegeMsg
parity census and trace-level sender--receiver variance summaries were already
known. The selection results described below had not been computed or inspected.

**Task.** An analyst can inspect the native ordering of a fixed fraction of
hours. Prioritize hours contributing most to the conditional variance of the
held-out net-sender minus net-receiver relay-count contrast. Independent hourly
permutations make the selected exact variances additive. The objective is
coverage of the conditional variance in eligible hours. No downstream user
outcomes are observed.

**Population and weights.** Use each of the same five public traces at the
original hourly origin. Remove self-contacts and preserve parallel events.
Freeze the groups by the existing cutoff rule: take the hour of the
zero-based event at index floor(N/2) in time order; only contacts strictly
before that hour contribute to each participant's outgoing minus incoming
contact count. A positive balance gives +1, a negative balance gives -1, and
a tied or unseen participant gets 0. Include the cutoff hour in evaluation.
An occupied evaluation hour qualifies if the two group totals both have
strictly positive marginal variance. Use these identical candidates for both
selectors and retain all five traces, including any zero-eligible case.

**One budget and ties.** The budget is ceil(n/10) of the n eligible hours
per trace, zero when n=0. Sort by decreasing variance and then increasing
integer hour index for both selectors. The exact score is Var(sender − receiver).
The approximate score is Var(sender) + Var(receiver), retaining each full
within-group covariance. Predefine no alternate budget, cutoff or subgroup
based on outcomes.

**Reporting.** Record eligible counts, budget, overlap and replacements
(budget minus overlap), and the proportion of eligible exact variance captured
by each selected set. Report lost variance as a percentage of the optimum
selected exact variance, with zero or undefined values as appropriate. Archive
all eligible-window scores, selected IDs, cutoff ties and exact numerators.
The two totals for ranking use exact integer numerators (12 times variance).
