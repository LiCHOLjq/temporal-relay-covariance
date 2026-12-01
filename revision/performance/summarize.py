"""Recompute kernel summaries and validate every case, trial and method."""
import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median, quantiles


def rows(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    base = args.directory
    env = json.loads((base/"environment.json").read_text())
    replicate_count = env["trials"]
    query_count = env["queries_per_weight"]
    methods = ("cache", "directed", "matrix", "csr")
    trials = rows(base/"trials.csv")
    memory = rows(base/"memory.csv")
    answers = rows(base/"answers.csv")
    cases = rows(base/"cases.csv")
    assert len({c["case"] for c in cases}) == len(cases) == 15
    assert len(trials) == len(cases)*replicate_count*len(methods)*2
    assert len(memory) == len(cases)*len(methods)
    assert len(answers) == len(cases)*2*query_count
    assert len({(r["case"],r["trial"],r["method"],r["weight"]) for r in trials}) == len(trials)
    assert len({(r["case"],r["method"]) for r in memory}) == len(memory)
    assert len({(r["case"],r["weight"],r["query"]) for r in answers}) == len(answers)
    by_run = defaultdict(dict)
    for r in trials:
        by_run[r["case"],r["method"],r["trial"]][r["weight"]] = r["build_ns"]
    assert all(k["sparse"] == k["dense"] for k in by_run.values())
    for c in cases:
        assert int(c["N"]) >= int(c["T"]) >= int(c["active"])
        assert int(c["absolute_bound"]) < 2**63
        if c["source"] == "synthetic":
            L, H, r = (int(c[x]) for x in ("L","H","multiplicity"))
            v = L if c["pooling"] == "shared" else L*H
            assert (int(c["N"]), int(c["T"]), int(c["active"]), int(c["diagonal"]), int(c["cross"])) == (
                    2*L*H*r, 2*L*H, 2*L*H, v, 2*v)
    grouped = defaultdict(list)
    for r in trials:
        grouped[r["case"],r["method"]].append(r)
    mem = {(r["case"],r["method"]):r for r in memory}
    summary = []
    for c in cases:
        case = c["case"]
        for method in methods:
            rs = grouped[case,method]
            assert len(rs) == 2*replicate_count
            if replicate_count % 4 == 0:
                assert all(n == replicate_count//4 for n in
                           Counter(r["position"] for r in rs if r["weight"] == "dense").values())
            row = dict(case=case, method=method)
            measurements = {
                "build_ms":[int(r["build_ns"])/1e6 for r in rs if r["weight"]=="dense"]
            }
            for weight in ("dense","sparse"):
                measurements[weight+"_us"] = [int(r["query_ns"])/(1000*query_count) for r in rs if r["weight"]==weight]
            for name, values in measurements.items():
                q1,_,q3 = quantiles(values, n=4, method="inclusive")
                row[name+"_median"] = median(values)
                row[name+"_q1"] = q1
                row[name+"_q3"] = q3
            row.update({k:int(v) for k,v in mem[case,method].items() if k not in ("case","method")})
            summary.append(row)
    with (base/"summary.csv").open("w",newline="") as stream:
        writer = csv.DictWriter(stream,list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    files = ("environment.json","trials.csv","memory.csv","answers.csv","cases.csv","summary.csv")
    (base/"SHA256SUMS").write_text("".join(
        hashlib.sha256((base/f).read_bytes()).hexdigest()+"  "+f+"\n" for f in files), encoding="ascii")


if __name__ == "__main__":
    main()
