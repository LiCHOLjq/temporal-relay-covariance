# Conditional order and window selection

The three analyses use exact integer counts, independently permuted time
buckets and the original aligned partition. No random seed is required.
Run with Python 3.10 or later and assertions enabled. Only the standard library
is required. The recorded experiment used one logical CPU on the designated
Linux x86-64 server with Python 3.12.3. The execution record gives the run
times, protocol hash, script hashes and hashes of the four numeric output files.

## Replay from the extracted artifact

Run these commands from the root that contains the **artifact**, **analysis**
and **revision** directories. The first step installs the five SHA-256-checked
source archives from SNAP. If they are already installed, use
**python3 prepare_inputs.py --check** from the artifact directory.

~~~sh
(cd artifact && python3 prepare_inputs.py)
mkdir -p replay/application
python3 revision/application/sender_groups.py \
  --data artifact/experiments/data \
  --published-stats analysis/experiments/structure/results \
  --output replay/application/sender_time_sensitivity.json
python3 revision/application/parity_census.py \
  --data artifact/experiments/data \
  --original-windows artifact/experiments/results/candidate_check.json \
  --out replay/application/all_window_rankings.csv
python3 revision/application/select_hours.py \
  --data artifact/experiments/data \
  --reference artifact/experiments/results/role_contrast.json \
  --out replay/application
python3 revision/application/verify_budget.py \
  --data artifact/experiments/data --results replay/application
~~~

## Outputs and checks

- **sender_time_sensitivity.json** compares the two ordering units in the
  hourly all-relay totals of CollegeMsg and Email EU. Each sender--native-time
  block is indivisible and blocks are randomly ordered within an hour. The
  file includes group-size histograms, exact variance numerators, eventwise
  reference checks and counts of explicitly enumerated small orders. A
  secondary denominator check adds all fixed cross-hour paths when no maximum
  lag is imposed. The paper's empirical replay comparisons use within-hour
  counts.
- **all_window_rankings.csv** covers every CollegeMsg window with positive
  variance in both parity groups. The exact and approximate rankings compare
  the variance of the odd-minus-even contrast. The approximation retains both
  full marginal group variances and drops only the covariance between groups.
  For each width the five comparison counts must sum to the number of
  unordered window pairs. Rows marked **published_sample** check the old
  stratified sample against its stored bucket IDs and classification counts.
- **budget_summary.csv** and **budget_windows.csv** implement the held-out role
  contrast under the separately locked **selection_protocol.md**. The window
  file contains all eligible bucket IDs, 12 times each variance, and the two
  selection flags. The summary gives aggregate exact numerators, counts of
  hours tied at the cutoff and how many tied hours were retained. A blank
  coverage or loss denotes zero eligible variance. With **--reference**, the
  historical split, event counts, both group marginals and whole evaluation
  contrast must agree with the prior calculation for every trace.
- **verify_budget.py** makes the additional check by directly enumerating
  eligible two-hop paths on labelled records and accumulating their weighted
  comparisons, separately from the endpoint multiplicity calculation. A
  separate ranking pass checks every selected ID and coverage numerator.
  This check passed for all 41,104 occupied evaluation hours and all 1,825
  eligible hours, including the two traces where the selectors disagreed.

**results/execution.json** records the three calculation scripts, the
selection protocol and the four result files from the server. The optional
independent verifier was run after retrieval. The supplied scripts check
the compressed data digests before computing. Compare the contents of a
replayed JSON file if running on a platform with different line endings.
