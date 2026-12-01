"""Census of exact vs group-independent rankings in the original CollegeMsg query."""
import argparse
import csv
import gzip
import hashlib
import json
import math
from collections import Counter
from itertools import combinations,groupby
from pathlib import Path

HERE=Path(__file__).resolve().parent
DIGEST="50ae2d98ed3bad9ddb18dbd495a89e5e10cfb8f7e86932827db29fc41b41f9fa"

def variance_numerators(edges):
    """Scaled by 12; weights in order are all, odds, evens, odds minus evens."""
    src,tar=Counter(),Counter()
    multiplicity=Counter(edges)
    for (u,v),n in multiplicity.items():
        src[u]+=n
        tar[v]+=n
    values=[0]*4
    for (u,v),n in multiplicity.items():
        rev=multiplicity[v,u]
        a,b=src[v]-rev,tar[u]-rev
        wu=(1,u%2,1-u%2,2*(u%2)-1)
        wv=(1,v%2,1-v%2,2*(v%2)-1)
        for i,(x,y) in enumerate(zip(wu,wv)):
            values[i]+=n*(a*y*y+(a*y-b*x)**2)
    return tuple(values)

def score(selections):
    counts=Counter()
    for (_,x1,y1),(_,x2,y2) in combinations(selections,2):
        dx,dy=x1-x2,y1-y2
        if dx*dy>0:
            counts["C"]+=1
        elif dx*dy<0:
            counts["D"]+=1
        elif dx==dy==0:
            counts["tie_both"]+=1
        elif dx==0:
            counts["tie_exact_only"]+=1
        else:
            counts["tie_approx_only"]+=1
    c,d=counts["C"],counts["D"]
    den=math.sqrt((c+d+counts["tie_exact_only"])*(c+d+counts["tie_approx_only"]))
    n=len(selections)
    assert sum(counts.values())==n*(n-1)//2
    return dict(windows=n,coupled=sum(x>y for _,x,y in selections),window_pairs=n*(n-1)//2,
                concordant=c,discordant=d,exact_tie_only=counts["tie_exact_only"],
                approximate_tie_only=counts["tie_approx_only"],both_tied=counts["tie_both"],
                tau_b=(c-d)/den if den else None)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data",type=Path,required=True)
    parser.add_argument("--original-windows",type=Path,help="Original candidate_check.json to verify the published sample")
    parser.add_argument("--out",type=Path,default=HERE/"all_window_rankings.csv")
    args=parser.parse_args()
    path=args.data/"CollegeMsg.txt.gz"
    assert hashlib.sha256(path.read_bytes()).hexdigest()==DIGEST
    records=[]
    with gzip.open(path,"rt") as f:
        for line in f:
            if not line.strip() or line.startswith("#"):
                continue
            u,v,t=map(int,line.split())
            if u!=v:
                records.append((t,u,v))
    records.sort()
    sample=json.loads(args.original_windows.read_text())["widths"] if args.original_windows else None
    output=[]
    for width in (60,3600,86400):
        eligible=[]
        for bucket,events in groupby(records,key=lambda row:row[0]//width):
            all_v,odd,even,contrast=variance_numerators([(u,v) for _,u,v in events])
            # odd and even are full group totals with all their internal covariances.
            approx=odd+even
            assert all_v+contrast==2*approx
            assert contrast>=approx
            if min(odd,even)>0:
                eligible.append((bucket,contrast,approx))
        output.append(dict(width_s=width,set="all_eligible",**score(eligible)))
        if sample:
            keys={r["bucket"] for r in sample[str(width)]["records"]}
            subset=[r for r in eligible if r[0] in keys]
            assert len(subset)==len(keys)
            outcome=score(subset)
            expected={60:(32,274,1,0,114,107),3600:(32,487,7,1,0,1),86400:(30,435,0,0,0,0)}[width]
            assert tuple(outcome[k] for k in ("windows","concordant","discordant","exact_tie_only",
                                              "approximate_tie_only","both_tied"))==expected
            output.append(dict(width_s=width,set="published_sample",**outcome))
    with args.out.open("w",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(output[0]))
        writer.writeheader()
        writer.writerows(output)
    for row in output:
        print(row)
if __name__=="__main__":
    main()
