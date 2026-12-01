"""Exact external path comparison and paired signed-query cost study."""
import argparse
import csv
import gc
import gzip
import hashlib
import itertools
import json
import os
import platform
import random
import sys
import time
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

import duckdb
import networkx as nx
import numpy as np
import scipy


def clock():
    return time.perf_counter_ns()


def read(path):
    records = []
    with gzip.open(path, "rt") as stream:
        for line in stream:
            if not line.strip() or line.startswith("#"):
                continue
            fields = line.replace(",", " ").split()
            u, v = map(int, fields[:2])
            if u != v:
                records.append((Decimal(fields[-1]), u, v))
    records.sort(key=lambda row: row[0])
    ids = sorted({u for _,u,v in records} | {v for _,u,v in records})
    index = {u:i for i,u in enumerate(ids)}
    bins, ranks = [], []
    for h, bucket in itertools.groupby(records, lambda row:int(row[0]//3600)):
        edges, ticks = [], []
        for rank, (_, ties) in enumerate(itertools.groupby(bucket, lambda row:row[0])):
            for _,u,v in ties:
                edges.append((index[u],index[v]))
                ticks.append(rank)
        bins.append(edges)
        ranks.append(ticks)
    return bins, ranks, len(ids)


def enumerate_variance(bins, w):
    var12 = 0
    for edges in bins:
        if len(edges)<2:
            continue
        by_src = defaultdict(list)
        for j,(u,v) in enumerate(edges):
            by_src[u].append((j,v))
        div = [0]*len(edges)
        for i,(u,v) in enumerate(edges):
            x = w[v]
            if x:
                for j,z in by_src.get(v,()):
                    if z != u:
                        var12 += x*x
                        div[i] += x
                        div[j] -= x
        var12 += sum(d*d for d in div)
    return var12


def nx_graphs(bins):
    graphs=[]
    for edges in bins:
        if len(edges)<2:
            graphs.append(None)
            continue
        graph=nx.MultiDiGraph()
        graph.add_edges_from((u,v,i) for i,(u,v) in enumerate(edges))
        graphs.append(graph)
    return graphs


def nx_pairs(graph):
    targets=set(graph)
    for u,deg in graph.out_degree():
        if deg:
            for path in nx.all_simple_edge_paths(graph,u,targets,cutoff=2):
                if len(path)==2:
                    yield path[0][2],path[1][2],path[0][1]


def indexed_pairs(edges):
    by_src=defaultdict(list)
    for j,(u,v) in enumerate(edges):
        by_src[u].append((j,v))
    for i,(u,v) in enumerate(edges):
        for j,z in by_src.get(v,()):
            if z!=u:
                yield i,j,v


def moments(bins, ranks, graphs=None):
    count=native2=mean2=var12=0
    for h,(edges, ticks) in enumerate(zip(bins,ranks)):
        if len(edges)<2: continue
        div=[0]*len(edges)
        pairs=indexed_pairs(edges) if graphs is None else nx_pairs(graphs[h])
        for i,j,v in pairs:
            count+=1
            native2+=2*(ticks[i]<ticks[j])+(ticks[i]==ticks[j])
            w=v%3-1
            mean2+=w
            var12+=w*w
            div[i]+=w
            div[j]-=w
        var12+=sum(d*d for d in div)
    return count,native2,mean2,var12


def sql_data(bins,ranks):
    db=duckdb.connect(config={"threads":1})
    cols=[[],[],[],[]]
    for h,(edges,ticks) in enumerate(zip(bins,ranks)):
        if len(edges)<2: continue
        for (u,v),t in zip(edges,ticks):
            cols[0].append(h)
            cols[1].append(t)
            cols[2].append(u)
            cols[3].append(v)
    db.execute("""CREATE TABLE ev AS SELECT row_number() over () as id, * FROM
      (SELECT unnest(?::INTEGER[]) h, unnest(?::INTEGER[]) t,
              unnest(?::INTEGER[]) u, unnest(?::INTEGER[]) v)""",cols)
    return db


SQL="""WITH p AS MATERIALIZED (
  SELECT a.id i,b.id j,(a.v%3)-1 AS w,
         CASE WHEN a.t<b.t THEN 2 WHEN a.t=b.t THEN 1 ELSE 0 END native2
  FROM ev a JOIN ev b ON a.h=b.h AND a.v=b.u AND a.u<>b.v
), divs AS (SELECT id,sum(d)::BIGINT AS d FROM
    (SELECT i AS id,w AS d FROM p UNION ALL SELECT j AS id,-w AS d FROM p)
    GROUP BY id)
SELECT count(*),coalesce(sum(native2),0),coalesce(sum(w),0),
  coalesce(sum(w*w),0)+(SELECT coalesce(sum(d*d),0) FROM divs) FROM p"""


def dump(path,rows):
    with path.open("w",newline="") as f:
        writer=csv.DictWriter(f, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def external(name,bins,ranks,answer,rows):
    methods=["index","networkx","duckdb"]
    for rep in range(-1,3):
        for position,method in enumerate(methods[rep%3:]+methods[:rep%3],1):
            gc.collect()
            t=clock()
            if method=="networkx":
                graph=nx_graphs(bins)
            if method=="duckdb":
                db=sql_data(bins,ranks)
            build=clock()-t if method!="index" else 0
            t=clock()
            if method=="index":
                out=moments(bins,ranks)
            elif method=="networkx":
                out=moments(bins,ranks,graph)
            else:
                out=tuple(map(int,db.execute(SQL).fetchone()))
            ev=clock()-t
            assert out==answer,(name,method,out,answer)
            if rep>=0:
                rows.append(dict(trace=name,trial=rep+1,position=position,method=method,build_ns=build,eval_ns=ev))
            if method=="duckdb": db.close()
            if method=="networkx": del graph


def repeated(name,bins,V,rows,expected):
    rng=random.Random(5917)
    weights=[[rng.choice((-1,0,1)) for i in range(V)] for j in range(64)]
    arrays=[np.asarray(w,dtype=np.int64) for w in weights]
    methods=["enumerate","cache","matrix","csr"]
    truth=None
    for rep in range(-1,4):
        for pos,method in enumerate(methods[rep%4:]+methods[:rep%4],1):
            gc.collect()
            start=clock()
            if method!="enumerate":
                obj=scaling.build(method,bins,V)
            build=clock()-start if method!="enumerate" else 0
            actual=[]
            prefixes=[]
            ts=clock()
            for w,nw in zip(weights,arrays):
                if method=="enumerate": value=enumerate_variance(bins,w)
                elif method=="cache": value=groups.evaluate(obj,w)
                elif method=="matrix": value=groups.query_matrix(obj,w)
                else: value=int(nw@(obj@nw))
                actual.append(value)
                prefixes.append(clock()-ts)
            if truth is None: truth=actual
            assert truth==actual
            if rep>=0:
                for k,t in enumerate(prefixes,1):
                    rows.append(dict(trace=name,trial=rep+1,position=pos,method=method,k=k,build_ns=build,eval_ns=t))
            if method!="enumerate": del obj
    expected.extend(dict(trace=name,query=i+1,var12=v) for i,v in enumerate(truth))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lib",type=Path,required=True,help="directory with benchmark.py and groups.py")
    p.add_argument("--performance",type=Path,help="directory with scaling.py; defaults to --lib")
    p.add_argument("--data",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    if any(args.out.iterdir()): p.error("output must be empty")
    sys.path[:0]=[str(args.lib.resolve()),str((args.performance or args.lib).resolve())]
    global groups,scaling
    import groups,scaling
    scaling.groups=groups
    cpu,allowed=scaling.select_cpu(None)
    env=dict(cpu=cpu,allowed_cpus=allowed,python=platform.python_version(),linux=platform.release(),
             processor=next(row.split(":",1)[1].strip() for row in Path("/proc/cpuinfo").read_text().splitlines()
                            if row.startswith("model name")),numpy=np.__version__,scipy=scipy.__version__,
             duckdb=duckdb.__version__,networkx=nx.__version__,threads={k:os.environ.get(k) for k in
             ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS")},seed=5917,
             code={p.name:scaling.digest(p) for p in (Path(__file__),Path(groups.__file__),Path(scaling.__file__))})
    st=time.monotonic()
    waits=int(Path("/proc/self/schedstat").read_text().split()[1])
    ext,bulk,truth,answers=[],[],[],[]
    for name,(f,sha) in scaling.FILES.items():
        assert scaling.digest(args.data/f)==sha
        bins,ranks,V=read(args.data/f)
        ref=moments(bins,ranks)
        assert ref[-1]==enumerate_variance(bins,[v%3-1 for v in range(V)])
        truth.append(dict(trace=name,pairs=ref[0],native2=ref[1],mean2=ref[2],var12=ref[3]))
        print("External",name,flush=True)
        external(name,bins,ranks,ref,ext)
        if name!="MathOverflow":
            print("Batch",name,flush=True)
            repeated(name,bins,V,bulk,answers)
    env["elapsed_s"]=time.monotonic()-st
    env["runnable_wait_s"]=(int(Path("/proc/self/schedstat").read_text().split()[1])-waits)/1e9
    for f,rows in (("external_trials",ext),("batch_trials",bulk),("external_answers",truth),("signed_answers",answers)):
        dump(args.out/(f+".csv"),rows)
    (args.out/"environment.json").write_text(json.dumps(env,indent=2)+"\n")
    print("Verified",len(truth),"external and",len(answers),"signed results.",flush=True)


if __name__=="__main__":
    main()
