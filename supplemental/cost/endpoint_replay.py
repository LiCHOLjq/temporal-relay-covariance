"""Measure the endpoint and native prefix kernels against the identical event index."""
import argparse
import gc
import json
import platform
import sys
from collections import Counter
from itertools import groupby
from pathlib import Path

import compare


def evaluate(bins,ranks,groups):
    count=native2=mean2=var12=0
    for edges,times in zip(bins,ranks):
        if len(edges)<2:
            continue
        for u,v,n,a,b in groups.coefficients(edges):
            wv,wu=v%3-1,u%3-1
            count+=n*a
            mean2+=n*a*wv
            var12+=n*(wv*wv*a+(wv*a-wu*b)**2)
        previous_in,previous_edges=Counter(),Counter()
        for _,stream in groupby(zip(times,edges),lambda row:row[0]):
            ties=[edge for t,edge in stream]
            for u,v in ties:
                native2+=2*(previous_in[u]-previous_edges[v,u])
            if len(ties)>1:
                tie_edges=Counter(ties)
                tie_in=Counter(v for u,v in ties)
                native2+=sum(n*(tie_in[u]-tie_edges[v,u]) for (u,v),n in tie_edges.items())
            for u,v in ties:
                previous_in[v]+=1
                previous_edges[u,v]+=1
    return count,native2,mean2,var12


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lib",type=Path,required=True)
    p.add_argument("--performance",type=Path)
    p.add_argument("--data",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    if any(args.out.iterdir()):p.error("choose an empty output directory")
    sys.path[:0]=[str(args.lib.resolve()),str((args.performance or args.lib).resolve())]
    import groups,scaling
    cpu,_=scaling.select_cpu(None)
    rows=[]
    for trace,(f,sha) in scaling.FILES.items():
        assert scaling.digest(args.data/f)==sha
        bins,ranks,_=compare.read(args.data/f)
        expected=compare.moments(bins,ranks)
        for rep in range(-1,4):
            methods=("index","endpoint") if rep%2==0 else ("endpoint","index")
            for pos,method in enumerate(methods,1):
                gc.collect()
                t=compare.clock()
                result=(compare.moments(bins,ranks) if method=="index" else evaluate(bins,ranks,groups))
                elapsed=compare.clock()-t
                assert result==expected
                if rep>=0:
                    rows.append(dict(trace=trace,trial=rep+1,position=pos,method=method,total_ns=elapsed,
                                 pairs=result[0],native2=result[1],mean2=result[2],var12=result[3]))
    compare.dump(args.out/"endpoint_trials.csv",rows)
    (args.out/"endpoint_environment.json").write_text(json.dumps(dict(python=platform.python_version(),
        cpu=cpu,code_sha256=scaling.digest(Path(__file__)),shared_code_sha256=scaling.digest(Path(compare.__file__))),indent=2)+"\n")


if __name__=="__main__":
    main()
