"""Paired kernel timings and separate allocation measurements for relay queries."""
import argparse
import csv
import gc
import gzip
import hashlib
import itertools
import json
import math
import os
import platform
import random
import sys
import time
import tracemalloc
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

import numpy as np
import scipy
from scipy.sparse import coo_matrix, csr_matrix


FILES = {
    "CollegeMsg": ("CollegeMsg.txt.gz", "50ae2d98ed3bad9ddb18dbd495a89e5e10cfb8f7e86932827db29fc41b41f9fa"),
    "EmailEU": ("email-Eu-core-temporal.txt.gz", "f6cc93249978e59d1aba111b55ea10ec553917419a3be1210012b5db3580efa6"),
    "BitcoinOTC": ("soc-sign-bitcoinotc.csv.gz", "6424ac981dad3a019f697fc1b9fcd85c19d8d9f039797758e9ffb6fea100c373"),
    "BitcoinAlpha": ("soc-sign-bitcoinalpha.csv.gz", "3a178611b9c2f39c9a0dc75936f28557317f1733319b49da4838232b3757cd76"),
    "MathOverflow": ("sx-mathoverflow-a2q.txt.gz", "1e160dcd3e685f7467f4869451899bae0299016080ae994895a900b57812ca78"),
}
METHODS = ("cache", "directed", "matrix", "csr")
SEED = 83521


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_trace(path):
    events = []
    with gzip.open(path, "rt") as stream:
        for line in stream:
            if line.startswith("#") or not line.strip():
                continue
            parts = line.replace(",", " ").split()
            u, v = map(int, parts[:2])
            if u != v:
                events.append((Decimal(parts[-1]), u, v))
    events.sort(key=lambda row: row[0])
    vertices = sorted({v for _, u, v in events} | {u for _, u, v in events})
    index = {v: i for i, v in enumerate(vertices)}
    return [[(index[u], index[v]) for _, u, v in bucket]
            for _, bucket in itertools.groupby(events, lambda row: int(row[0] // 3600))], len(vertices)


def rings(L, H, r, shared):
    bins = []
    for h in range(H):
        offset = 0 if shared else L*h
        bins.append([(offset+u, offset+(u+d) % L)
                     for _ in range(r) for u in range(L) for d in (1, 3)])
    return bins, L if shared else H*L


def all_terms(bins):
    return itertools.chain.from_iterable(groups.coefficients(b) for b in bins)


def build(method, bins, vertices):
    if method == "cache":
        return list(all_terms(bins))
    if method == "matrix":
        return groups.compile_matrix(bins)
    if method == "directed":
        coefficients = {}
        for u, v, n, a, b in all_terms(bins):
            key = (u, v)
            entry = coefficients.get(key)
            if entry is None:
                entry = coefficients[key] = [0, 0, 0]
            entry[0] += n*(a+a*a)
            entry[1] += n*b*b
            entry[2] -= 2*n*a*b
        return [(u, v, x, y, z) for (u,v), (x,y,z) in coefficients.items()]
    rows, cols, values = [], [], []
    for u, v, n, a, b in all_terms(bins):
        if a:
            rows.append(v); cols.append(v); values.append(n*(a+a*a))
        if b:
            rows.append(u); cols.append(u); values.append(n*b*b)
        if a and b:
            i,j = (u,v) if u<v else (v,u)
            rows.append(i); cols.append(j); values.append(-2*n*a*b)
    # COO-to-CSR conversion coalesces duplicate coordinates. Each cross
    # coefficient already contains both symmetric contributions to the form.
    return coo_matrix((np.asarray(values, dtype=np.int64),
                       (np.asarray(rows, dtype=np.int32), np.asarray(cols, dtype=np.int32))),
                      shape=(vertices, vertices)).tocsr()


class SparseWeights(dict):
    def __missing__(self, vertex):
        return 0


def weights(vertices, count):
    rng = random.Random(SEED)
    queries = {}
    support_sizes = {"dense": vertices, "sparse": max(1, math.ceil(.01*vertices))}
    for name, k in support_sizes.items():
        q = []
        for _ in range(count):
            ids = list(range(vertices)) if k == vertices else sorted(rng.sample(range(vertices), k))
            signs = [rng.choice((-1, 1)) for _ in ids]
            if name == "dense":
                py = signs
                ar = np.array(signs, dtype=np.int64)
            else:
                py = SparseWeights(zip(ids, signs))
                ar = csr_matrix((np.asarray(signs, dtype=np.int64), np.array(ids, dtype=np.int32),
                                 np.array([0, k], dtype=np.int32)), shape=(1, vertices))
            q.append((py, ar))
        queries[name] = q
    return queries


def query(method, obj, inputs, kind):
    w, ar = inputs
    if method == "cache":
        return groups.evaluate(obj, w)
    if method == "matrix":
        return groups.query_matrix(obj, w)
    if method == "directed":
        total = 0
        for u, v, c1, c2, c3 in obj:
            wu, wv = w[u], w[v]
            total += c1*wv*wv + c2*wu*wu + c3*wu*wv
        return total
    if kind == "dense":
        return int(ar @ (obj @ ar))
    return int(((ar @ obj) @ ar.T)[0, 0])


def proc_memory():
    result = {}
    for row in Path("/proc/self/status").read_text().splitlines():
        name = row.partition(":")[0]
        if name in ("VmHWM", "VmRSS"):
            result[name] = int(row.split()[1])*1024
    return result


def child_rss(method, bins, vertices):
    """Fresh fork per build. A child's RSS includes input, interpreter, libraries."""
    tx, rx = os.pipe()
    pid = os.fork()
    if pid == 0:
        try:
            os.close(tx)
            gc.collect()
            Path("/proc/self/clear_refs").write_text("5\n")
            before = proc_memory()["VmRSS"]
            obj = build(method, bins, vertices)
            after = proc_memory()
            assert obj is not None
            os.write(rx, json.dumps([before, after["VmHWM"], after["VmRSS"]]).encode())
            os._exit(0)
        except BaseException:
            os._exit(1)
    os.close(rx)
    result = os.read(tx, 256)
    os.close(tx)
    _, status = os.waitpid(pid, 0)
    if status:
        raise RuntimeError("RSS child failed")
    return json.loads(result)


def cpu_ticks():
    result = {}
    for line in Path("/proc/stat").read_text().splitlines():
        words = line.split()
        if words[0].startswith("cpu") and words[0][3:].isdigit():
            fields = list(map(int, words[1:9]))
            result[int(words[0][3:])] = (sum(fields), sum(fields)-fields[3]-fields[4])
    return result


def siblings(cpu):
    path = Path("/sys/devices/system/cpu") / f"cpu{cpu}/topology/thread_siblings_list"
    result = []
    for span in path.read_text().strip().split(","):
        bounds = list(map(int, span.split("-")))
        result.extend(range(bounds[0], bounds[-1]+1))
    return result


def select_cpu(requested):
    allowed = sorted(os.sched_getaffinity(0))
    t0 = cpu_ticks()
    time.sleep(1)
    t1 = cpu_ticks()
    busy = {i: (t1[i][1]-t0[i][1])/max(1, t1[i][0]-t0[i][0]) for i in allowed}
    chosen = requested if requested is not None else min(allowed, key=lambda i: (
        max(busy.get(j,1) for j in siblings(i)), busy[i], i))
    os.sched_setaffinity(0, {chosen})
    return chosen, len(allowed)


def write_csv(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def run_case(name, bins, V, design, args, results):
    timing, memory, cases, answers = results
    inputs = weights(V, args.queries)
    T = sum(len(set(b)) for b in bins)
    sample = build("cache", bins, V)
    bound = sum(n*(a+(a+b)**2) for _, _, n, a, b in sample)
    assert bound < 2**63 and V < 2**31 and 3*len(sample) < 2**31
    exact = {k: [query("cache", sample, q, k) for q in qs] for k, qs in inputs.items()}
    for kind, values in exact.items():
        for i, result in enumerate(values):
            answers.append(dict(case=name, weight=kind, query=i+1, var12=result))
    active = len(sample)
    del sample
    case = dict(case=name, **design, N=sum(map(len,bins)), T=T, V=V, H=len(bins), active=active,
                diagonal=0, cross=0, directed_pairs=0, sparse_k=max(1, math.ceil(.01*V)),
                absolute_bound=bound)
    for method in METHODS:
        gc.collect()
        rss0, rss_peak, rss1 = child_rss(method, bins, V)
        gc.collect()
        tracemalloc.start()
        obj = build(method, bins, V)
        _, peak = tracemalloc.get_traced_memory()
        gc.collect()
        retained, _ = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        if method == "matrix":
            case["diagonal"], case["cross"] = map(len, obj)
        if method == "directed":
            case["directed_pairs"] = len(obj)
        if method == "csr":
            assert obj.nnz == case["diagonal"]+case["cross"]
        row = dict(case=name, method=method, build_peak_bytes=peak, retained_bytes=retained,
                   rss_before_bytes=rss0, rss_peak_bytes=rss_peak, rss_after_bytes=rss1)
        for k, qs in inputs.items():
            gc.collect()
            tracemalloc.start()
            actual = [query(method, obj, q, k) for q in qs]
            _, row[k+"_query_peak_bytes"] = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            assert actual == exact[k]
        del obj
        memory.append(row)
    cases.append(case)
    # One warm-up followed by cyclically shifted and reversed method orders.
    for rep in range(-1,args.trials):
        shift = rep % len(METHODS)
        ordering = METHODS[shift:] + METHODS[:shift]
        if (rep // len(METHODS)) % 2: ordering = ordering[::-1]
        for position, method in enumerate(ordering,1):
            gc.collect()
            start = time.perf_counter_ns()
            obj = build(method, bins, V)
            build_ns = time.perf_counter_ns()-start
            order = ("dense", "sparse") if (rep+position)%2 == 0 else ("sparse","dense")
            for k in order:
                start = time.perf_counter_ns()
                actual = [query(method, obj, q, k) for q in inputs[k]]
                query_ns = time.perf_counter_ns()-start
                assert actual == exact[k]
                if rep>=0:
                    timing.append(dict(case=name, trial=rep+1, position=position, method=method,
                                       weight=k, queries=args.queries, build_ns=build_ns, query_ns=query_ns))
            del obj
    print(name, case["N"], "events, complete", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lib", required=True, type=Path, help="directory with original groups.py and benchmark.py")
    parser.add_argument("--data", required=True, type=Path, help="directory containing the five named SNAP archives")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--trials", type=int, default=8)
    parser.add_argument("--queries", type=int, default=8)
    parser.add_argument("--cpu", type=int)
    args = parser.parse_args()
    if args.trials < 1 or args.queries < 1:
        parser.error("positive trials and queries required")
    args.out.mkdir(parents=True, exist_ok=True)
    if any(args.out.iterdir()):
        parser.error("output directory must be empty")
    sys.path.insert(0, str(args.lib.resolve()))
    global groups
    import groups
    assert all(digest(args.data/f) == sha for f,sha in FILES.values())
    cpu, allowed = select_cpu(args.cpu)
    siblings_other = [i for i in siblings(cpu) if i != cpu]
    environment = dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                       os=platform.system(), kernel=platform.release(), architecture=platform.machine(),
                       cpu_model=next(row.partition(":")[2].strip() for row in
                           Path("/proc/cpuinfo").read_text().splitlines() if row.startswith("model name")),
                       allowed_cpus=allowed, worker_cpu=cpu, warmups=1, trials=args.trials,
                       queries_per_weight=args.queries, seed=SEED,
                       thread_limits={x:os.environ.get(x) for x in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")},
                       files={f:sha for f,sha in FILES.values()},
                       code={p.name:digest(p) for p in (Path(__file__), args.lib/"groups.py",args.lib/"benchmark.py")})
    results = ([], [], [], [])
    ticks0 = cpu_ticks()
    wait0 = int(Path("/proc/self/schedstat").read_text().split()[1])
    start = time.monotonic()
    for name, (file, _) in FILES.items():
        bins,V = read_trace(args.data/file)
        run_case(name,bins,V,dict(source="observed",L="",multiplicity="",pooling=""),args,results)
        del bins
    configurations = list(itertools.product((128,1024), (8,), (1,8), ("shared","disjoint")))
    configurations.extend((1024,64,8,p) for p in ("shared","disjoint"))
    for L, H, r, pool in configurations:
        bins,V = rings(L,H,r,pool == "shared")
        run_case(f"ring_{L}_{H}_{r}_{pool}",bins,V,dict(source="synthetic",L=L,multiplicity=r,
                 pooling=pool),args,results)
        del bins
    ticks1 = cpu_ticks()
    environment.update(elapsed_seconds=time.monotonic()-start,
                       runnable_wait_seconds=(int(Path("/proc/self/schedstat").read_text().split()[1])-wait0)/1e9,
                       sibling_busy_ticks={str(i):ticks1[i][1]-ticks0[i][1] for i in siblings_other})
    for file, rows in zip(("trials","memory","cases","answers"), results):
        write_csv(args.out/(file+".csv"), rows)
    (args.out/"environment.json").write_text(json.dumps(environment,indent=2)+"\n")


if __name__ == "__main__":
    main()
