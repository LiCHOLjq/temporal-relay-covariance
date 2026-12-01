# Ordering unit, conditional moments and decision diagnostics

The analyses use the standard library with Python 3.10 or later. The
five-trace grouping and selection calculations ran sequentially on one
logical CPU of the designated Linux experiment server. They use exact
integer arithmetic and have no random seed. The source SHA-256 values,
reference eligible-pair counts, record counts and eventwise variance
numerators are verified before writing the results. The source timestamps
are read as exact decimals, self-contacts are removed and parallel contacts
remain distinct.

## Replay

From the extracted research archive root, obtain the original source files
with the input preparation command in the artifact README. For an existing
installation, the following commands write a separate replay:

~~~sh
(cd artifact && python3 prepare_inputs.py --check)
mkdir -p replay/empirical
python3 supplemental/empirical/empirical.py \
  --data artifact/experiments/data \
  --manifest artifact/snap_sources.json \
  --widths analysis/experiments/structure/results/width_statistics.csv \
  --windows revision/application/results/budget_windows.csv \
  --out replay/empirical
python3 supplemental/empirical/check_structure.py \
  --structure analysis/experiments/structure/results \
  --oracle artifact/experiments/independent_results.json \
  --out replay/empirical
python3 supplemental/empirical/print_tables.py moments \
  --structure analysis/experiments/structure/results
python3 supplemental/empirical/print_tables.py phases \
  --structure analysis/experiments/structure/results
~~~

The original program and protocol for the budget task are under
**revision/application**. The two printed tables use the existing exact
moment and phase outputs from **analysis/experiments/structure/results**.
All 45 trace, width and query combinations and all 60 trace, width and phase
combinations are enumerated explicitly in the supplementary PDF.

## Reading the output

- **all_logs.csv** summarizes the two hourly order laws for the all-relay
  query. A contact belongs to a block if it shares both sender and native
  time with the other members. **affected** counts records in blocks larger
  than one. A shared label does not establish a true broadcast or send
  operation. Variance numerators have a multiplier of 12. **cross_hour**
  counts all three-distinct-vertex paths satisfying strict precedence
  between hours, without a duration limit. Add this fixed count to the
  within-hour mean to recover the full-stream mean.
- **changed_hours.csv** records every hour with a nonzero change of variance.
  The three signed contributions in each row sum to the change in 12 times
  the variance. They represent repetitions of the same ordered comparison,
  opposing comparisons of a common block pair, and within-block
  cross-products of signed event imbalances. The sum is verified in every
  hour, including unchanged hours. The file contains derived hour indices
  and signed counts only.
- **decision_margins.csv** uses the original eligible windows and fixed
  inspection budget. It adds the exact and marginal-score cutoff and
  runner-up values, replaced count, and the number replaced as a
  percentage of the budget. Its coverage numerators permit checking this
  set-based measure against the previously reported loss of optimal variance
  coverage.
- **bound_and_sign_checks.json** summarizes per-bucket attainment of the
  density bound, tie-adjusted ranks for pooled-ceiling tightness, the
  two signed components in every decreasing hour, and overlap of the
  original 56 oracle fixture entries with the larger unweighted
  configuration design (allowing arbitrary relabelling of vertices).
  Calculation of oracle overlap ignores the query weights and retains
  duplicate entries from the original fixture list if present.
- **execution.json** records the environment and hashes of the three CSVs
  from the new server calculation. The structure and oracle summaries and
  table rendering are deterministic postprocessing of stored results.
