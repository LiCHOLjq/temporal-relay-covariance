"""Summarize paired batch and external timings, and reproduce supplementary diagnostics."""
import argparse
import csv
import math
from pathlib import Path
from statistics import correlation,median


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def write(path,rows):
    with path.open("w",newline="") as f:
        w=csv.DictWriter(f,list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def midrank(xs):
    return [1+sum(y<x for y in xs)+(sum(y==x for y in xs)-1)/2 for x in xs]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("results",type=Path)
    p.add_argument("--daily",type=Path,required=True,help="daily_summary.csv")
    p.add_argument("--memory",type=Path,required=True,help="scaling study's summary.csv")
    p.add_argument("--native",type=Path,required=True,help="native_replay.csv")
    args=p.parse_args()
    out=args.results
    native={r["dataset"].replace("A2Q",""):r for r in read(args.native)}
    for a in read(out/"external_answers.csv"):
        ref=native[a["trace"]]
        assert int(a["native2"])==2*int(ref["earlier"])+int(ref["ties"])
        assert int(a["pairs"])==int(ref["eligible"])
    batch=read(out/"batch_trials.csv")
    assert len(batch)==4*4*4*64
    s=[]
    for trace in dict.fromkeys(r["trace"] for r in batch):
        lookup={(r["method"],int(r["trial"]),int(r["k"])):r for r in batch if r["trace"]==trace}
        def component(m,t,k,field):
            row=lookup[m,t,k]
            if field=="total":return (int(row["build_ns"])+int(row["eval_ns"]))/1e6
            return int(row[field])/1e6
        def stat(m,k,field):return median(component(m,t,k,field) for t in range(1,5))
        for m in ("matrix","csr"):
            row=dict(trace=trace,method=m,build_ms=stat(m,64,"build_ns"),
                     query_us=1000*stat(m,64,"eval_ns")/64,
                     enum_query_ms=stat("enumerate",64,"eval_ns")/64,
                     build_share=stat(m,64,"build_ns")/stat(m,64,"total"))
            for ref in ("cache","enumerate"):
                loss=[k for k in range(1,65) if stat(m,k,"total")>=stat(ref,k,"total")]
                row[ref+"_cross"]=max(loss,default=0)+1
                amort=(stat(m,64,"build_ns")-stat(ref,64,"build_ns"))/((stat(ref,64,"eval_ns")-stat(m,64,"eval_ns"))/64)
                row[ref+"_predicted"]=max(1,math.floor(amort)+1)
                row[ref+"_factor"]=stat(ref,64,"total")/stat(m,64,"total")
                row[ref+"_eval_factor"]=stat(ref,64,"eval_ns")/stat(m,64,"eval_ns")
            s.append(row)
    write(out/"batch_summary.csv",s)
    ext=read(out/"external_trials.csv")
    assert len(ext)==5*3*3
    s=[]
    for trace,method in dict.fromkeys((r["trace"],r["method"]) for r in ext):
        rs=[r for r in ext if r["trace"]==trace and r["method"]==method]
        b=[int(r["build_ns"])/1e6 for r in rs]
        ev=[int(r["eval_ns"])/1e6 for r in rs]
        s.append(dict(trace=trace,method=method,build_ms=median(b),eval_ms=median(ev),
                      total_ms=median(x+y for x,y in zip(b,ev))))
    write(out/"external_summary.csv",s)
    anchor=read(out/"endpoint_trials.csv")
    answer={r["trace"]:r for r in read(out/"external_answers.csv")}
    for r in anchor:
        assert all(int(r[k])==int(answer[r["trace"]][k]) for k in ("pairs","native2","mean2","var12"))
    assert len(anchor)==5*2*4
    s=[]
    for trace in answer:
        row=dict(trace=trace)
        for method in ("index","endpoint"):
            vals=[int(r["total_ns"])/1e6 for r in anchor if r["trace"]==trace and r["method"]==method]
            row[method+"_ms"]=median(vals)
        s.append(row)
    write(out/"endpoint_summary.csv",s)
    columnar=read(out/"columnar_trials.csv")
    assert len(columnar)==40
    for r in columnar:
        assert all(int(r[k])==int(answer[r["trace"]][k]) for k in ("pairs","native2","mean2","var12"))
    s=[]
    for trace in answer:
        for method in ("duckdb_arrow","index"):
            a=[r for r in columnar if r["trace"]==trace and r["method"]==method]
            bs=[int(r["build_ns"])/1e6 for r in a]
            ev=[int(r["eval_ns"])/1e6 for r in a]
            s.append(dict(trace=trace,method=method,build_ms=median(bs),eval_ms=median(ev),
                          total_ms=median(x+y for x,y in zip(bs,ev))))
    write(out/"columnar_summary.csv",s)
    daily=[d for d in read(args.daily) if d["scope"]=="full"]
    x=[float(d["pairs_per_contact"]) for d in daily]
    y=[float(d["enumeration_over_endpoint"]) for d in daily]
    rho=correlation(midrank(x),midrank(y))
    s=[]
    for j,r in enumerate(daily):
        train=[i for i,d in enumerate(daily) if d["dataset"]!=r["dataset"]]
        cut=(max(x[i] for i in train if y[i]<1)+min(x[i] for i in train if y[i]>1))/2
        s.append(dict(trace=r["dataset"],width=r["width_s"],m_over_n=x[j],F=y[j],threshold=cut,
                      predicted_endpoint=int(x[j]>cut),observed_endpoint=int(y[j]>1),rho=rho))
    write(out/"density_check.csv",s)
    memory=[dict(case=r["case"],method=r["method"],retained_bytes=r["retained_bytes"],
                 peak_bytes=r["build_peak_bytes"]) for r in read(args.memory) if r["case"].startswith("ring_")]
    assert len(memory)==40
    write(out/"ring_memory.csv",memory)


if __name__=="__main__":
    main()
