# External path enumeration and signed batch cost

The external comparison measures three implementations of the same four-output query on five hourly logs. The NetworkX backend constructs a directed multigraph per bucket and uses its published [simple edge path iterator](https://networkx.org/documentation/networkx-3.4.2/reference/algorithms/generated/networkx.algorithms.simple_paths.all_simple_edge_paths.html). Event-copy keys distinguish parallel contacts. The [DuckDB](https://duckdb.org/) backend executes the event self-join, event-key aggregation, and reductions. The adapter and SQL text are in this directory. A third implementation uses a Python index by source. The first output counts eligible event pairs. The second is twice the native-order count with half credit for equal timestamps. The third and fourth are the signed conditional mean times two and variance times twelve; the rank-indexed weight is the vertex index modulo three minus one.

The batch study performs 64 actual signed variance queries per primary trace and per method, including enumeration from scratch. Common bucketed event lists and native input formats for the weights are constructed outside the timers. The build charge starts with those lists. Times are elapsed nanoseconds. The archived server session used one pinned logical CPU and the package versions recorded in the environment file.

## Reproduce

Use Linux and Python 3.12. Provide the five SNAP archives named and verified by the original scaling study. The flags accept either the research artifact layout or a checkout containing the same modules and derived datasets. In this example, set the variables to their locations before running the commands. COST is this directory, LIB contains the original groups.py and benchmark.py, PERFORMANCE contains scaling.py, DATA contains the five compressed logs, DAILY is the directory containing daily_summary.csv, and STRUCTURE contains native_replay.csv. Use an empty directory for OUTPUT.

```sh
python -m pip install numpy==2.2.6 scipy==1.15.3 networkx==3.4.2 duckdb==1.2.2 pyarrow==19.0.1
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONHASHSEED=0
python "$COST/compare.py" --lib "$LIB" --performance "$PERFORMANCE" --data "$DATA" --out "$OUTPUT"
python "$COST/endpoint_replay.py" --lib "$LIB" --performance "$PERFORMANCE" --data "$DATA" --out "$OUTPUT/endpoint"
python "$COST/columnar.py" --lib "$LIB" --performance "$PERFORMANCE" --data "$DATA" --out "$OUTPUT/columnar"
cp "$OUTPUT"/endpoint/endpoint_* "$OUTPUT/"
cp "$OUTPUT"/columnar/columnar_* "$OUTPUT/"
python "$COST/summarize.py" "$OUTPUT" --daily "$DAILY/daily_summary.csv" \
  --memory "$PERFORMANCE/results/summary.csv" --native "$STRUCTURE/native_replay.csv"
python "$COST/table_rows.py" "$OUTPUT" external
python "$COST/table_rows.py" "$OUTPUT" batch
python "$COST/table_rows.py" "$OUTPUT" memory
```

The external comparison uses one warm-up and three paired executions with rotated positions. The batch comparison uses one warm-up and four paired executions under the same rotation rule. Each prefix includes a single construction and the cumulative evaluation time. Passing the answers through Python and reading the clock at each query boundary is included for all batch implementations. Enumerator evaluation builds and discards its bucket-local index on each query. The library comparisons include building the graph or in-memory table and operate on hourly buckets with at least two events. For a stored graph or table the reported evaluation time can be read separately. The external methods expose different input representations and operators. They run the same four-output task, including native timestamp ordering, which differs from the variance-only batch task.

Two further paired sessions used the same pinned-worker protocol, one warm-up and four measured repetitions per log. The first compared the index against an endpoint calculation for the conditional moments and an incoming-event prefix calculation for the native-order expectation. The next compared the index against the same DuckDB SQL using bulk Arrow registration in place of the original conversion of four Python lists into SQL parameters. The published bulk results include opening the connection, preparing lists, creating the Arrow columns, and materializing the event table. The older parameter-loader timings are retained to allow inspection of the ingestion effect.

## Files

* external_trials.csv and batch_trials.csv contain trial, method position, workload, construction and evaluation times. Prefix rows repeat the construction time for the same trial and method.
* external_answers.csv and signed_answers.csv contain exact integer outputs. The summarizer verifies all five eligible-pair and native-order counts against the independently archived replay.
* batch_summary.csv and external_summary.csv give medians, full-batch ratios and crossover calculations.
* density_check.csv contains ten matched hourly/daily workloads, with a leave-one-trace-out midpoint threshold on pairs per retained event.
* ring_memory.csv contains incremental retained and peak allocations in bytes from the earlier scaling study. Each size was measured in a separate allocation-traced build.
* environment.json records package versions, pinned logical CPU and SHA-256 digests of the scripts used on the server.
* endpoint_trials.csv and columnar_trials.csv contain the two additional sessions, with exact outputs for each trial. Their summaries and environment records are supplied alongside the raw data. SHA256SUMS records file digests for verifying byte integrity.

See the pinned SciPy implementation of [coordinate-to-CSR conversion](https://github.com/scipy/scipy/blob/v1.15.3/scipy/sparse/_coo.py), [duplicate elimination](https://github.com/scipy/scipy/blob/v1.15.3/scipy/sparse/_compressed.py), and [per-row index sorting](https://github.com/scipy/scipy/blob/v1.15.3/scipy/sparse/sparsetools/csr.h) for the operations behind the CSR complexity discussion.
