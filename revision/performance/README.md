# Computational scaling and memory

The archived measurements compare four exact implementations on five hourly contact logs and ten deterministic ring workloads. Each returns twelve times the variance of a signed relay query as an integer. The dense and sparse workloads use eight fixed vectors each. All methods check every query against the arbitrary-precision term cache in one warm-up and eight paired executions.

## Reproduce

Run on Linux with readable CPU topology, affinity and process scheduler counters and with writable `/proc/self/clear_refs` for the worker's own forked processes. The recorded session used CPython 3.12.3, NumPy 2.2.6 and SciPy 1.15.3. The `results/environment.json` file gives the processor, operating system, source-file digests, thread limits and input digests. From the root of the extracted review artifact, retrieve the five SNAP source archives using the artifact's data instructions and place them in `artifact/experiments/data/`. Then run the following commands with an empty output directory.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install numpy==2.2.6 scipy==1.15.3
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
python analysis/experiments/performance/scaling.py \
  --lib artifact/experiments --data artifact/experiments/data --out replay/performance
python analysis/experiments/performance/summarize.py replay/performance
python analysis/experiments/performance/table_rows.py real replay/performance
python analysis/experiments/performance/table_rows.py rings_matrix replay/performance
python analysis/experiments/performance/table_rows.py rings_others replay/performance
```

The study directory and raw-input directory can reside elsewhere with the same command-line arguments. `scaling.py` checks the compressed archive digests, drops self-contacts, parses timestamps with decimal arithmetic, sorts contacts stably by timestamp, floors nonnegative timestamps to hours from the time origin in each source, and maps sorted vertices to consecutive integer indices before measurement. The script selects a logical CPU after sampling activity for one second. The `--cpu` option can fix that choice. Execution times and memory measurements depend on the environment. Fixed design rows and signed integer results can be compared directly with the archived `cases.csv` and `answers.csv`.

## Outputs

| File | Content |
| --- | --- |
| `cases.csv` | Events, vertices, occupied buckets and directed types, active cached terms, diagonal and unordered cross entries, distinct active global ordered pairs, support size, and a bound validating 64-bit arithmetic. |
| `answers.csv` | The exact integer variance numerator for every workload, vector type, and query position. |
| `trials.csv` | Build and batch-evaluation nanoseconds, paired trial positions, and batch sizes. Each method was built once per execution. The identical build time is recorded on the two weight rows. |
| `memory.csv` | Incremental traced build peak, live allocations after collection, batch-evaluation peak for each weight type, and Linux RSS before construction, after construction, and at the high-water mark in a separate untraced process. All memory columns use bytes. |
| `summary.csv` | Medians and linearly interpolated quartiles of build ms and per-query microseconds, plus the memory observations. |
| `environment.json` | Environment and source details. Scheduler counters span the full experiment including preparation, profiling, and child waits. |
| `SHA256SUMS` | Digests of the six result files. Run `sha256sum -c SHA256SUMS` from the archived results directory. |

The exact integer checks run after each timed batch. The measured build begins with bucketed event lists. It includes counting multiplicities, deriving endpoint counts, and creating the selected representation. Queries use prebuilt weights in each implementation's native input format (Python lists or dictionaries, NumPy arrays or SciPy sparse rows). Elapsed times exclude reading, sorting, vertex indexing, input bucketing, and weight preparation. The separate allocation measurements use Python tracing with the inputs already loaded. Resident memory comes from an untraced forked worker and includes those inputs, the runtime, libraries and allocator arenas.

The ring cases cross two vertex counts, two multiplicities, and shared or disjoint vertex identifiers over eight buckets. The two largest expand the high settings to 64 buckets. Each vertex has outgoing types to its first and third clockwise neighbors. With shared identifiers the same contact types recur across buckets. In the disjoint condition the per-bucket graph and multiplicities stay fixed and different buckets have separate vertex sets. We compare the per-bucket term cache, the across-bucket directed coefficient cache, the pooled Python matrix, and an independent SciPy COO-to-CSR quadratic form. Dense and sparse weights have signs in {-1,+1} on their support. The sparse support is sampled uniformly without replacement from all vertices of the workload, including vertices with zero diagonal.
