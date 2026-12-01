"""Summarize the extremal bounds, original oracle overlap, and grouping diagnoses."""
import argparse
import csv
import gzip
import json
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import permutations
from pathlib import Path
from statistics import correlation

def canonical(edges):
    labels = sorted({v for edge in edges for v in edge})
    return min(tuple(sorted((mapping[u],mapping[v]) for u,v in edges))
               for p in permutations(range(len(labels))) for mapping in [dict(zip(labels,p))])

def ranks(values):
    return [1+sum(a<x for a in values)+(sum(a==x for a in values)-1)/2 for x in values]

def structure(struct_dir):
    grouped = defaultdict(list)
    with gzip.open(struct_dir/"buckets.csv.gz","rt") as stream:
        for row in csv.DictReader(stream):
            m,n,w=map(int,(row["m"],row["contacts"],row["width_s"]))
            if m:
                assert m<=n*n//3
                grouped[w].append((m,n,Fraction(m,n*n//3),row["dataset"]))
    result={}
    for w,rows in grouped.items():
        equal=[r for r in rows if r[2]==1]
        largest=max(r[0] for r in rows)
        max_density=max(Fraction(m,n) for m,n,_,_ in rows)
        result[str(w)]=dict(positive_buckets=len(rows),attain=len(equal),largest_attaining_n=max(r[1] for r in equal),
            attaining_sizes=dict(Counter(n for _,n,_,_ in equal)),max_m=largest,max_density=str(max_density),
            ratio_of_separate_maxima=float(max_density)/(largest/3)**0.5)
    with (struct_dir/"width_statistics.csv").open(newline="") as f:
        a=[(Fraction(int(r["sum_m_squared"]),int(r["m"])),
            Fraction(int(r["var12"]), int(r["sum_m_squared"])+2*int(r["m"]))) for r in csv.DictReader(f)]
    return result,correlation(ranks([p for p,q in a]),ranks([q for p,q in a]))

def oracle_overlap(oracle):
    # Full sweep of all non-loop multisets on <=4 vertices through 5 copies,
    # and on <=3 vertices with 6 or 7 copies, plus the named extra fixtures.
    motifs=[[(0,1)]+[(1,2)]*m for m in range(1,8)]
    motifs.extend([[(i,(i+1)%n) for i in range(n)] for n in range(3,9)])
    motifs.extend([[(0,1),(1,2),(2,0)]*2,[(0,1),(1,2),(2,3)]])
    extra={canonical(m) for m in motifs if len({v for e in m for v in e})<=6}
    common=[]
    for row in json.loads(oracle.read_bytes())["fixtures"]:
        edges=row["events"]
        n=len(edges); v=len({x for e in edges for x in e})
        if (n<=5 and v<=4) or (n in (6,7) and v<=3) or canonical(edges) in extra:
            common.append(row["name"])
    return common

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--structure",type=Path,required=True)
    p.add_argument("--oracle",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    density,rho=structure(args.structure)
    components=defaultdict(Counter)
    with (args.out/"changed_hours.csv").open(newline="") as f:
        for r in csv.DictReader(f):
            change,same,opp,imb=(int(r[k]) for k in ("delta12","cooriented12","opposed12","imbalance12"))
            if change<0:
                components[r["dataset"]][str((same+opp<0,imb<0))]+=1
    common=oracle_overlap(args.oracle)
    (args.out/"bound_and_sign_checks.json").write_text(json.dumps(dict(density=density,
        spearman_attainment_vs_occupancy=rho,overlapping_original_fixture_entries=common,
        decreases_by_negative_arc_and_imbalance_terms=components),indent=2)+"\n",encoding="utf-8")

if __name__=="__main__":
    main()
