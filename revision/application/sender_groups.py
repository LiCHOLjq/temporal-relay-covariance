"""Same-sender/same-native-time sensitivity and exact finite checks on two logs."""
import argparse
import csv
import gzip
import hashlib
import json
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import groupby, permutations
from pathlib import Path

FILES = {
    "CollegeMsg": ("CollegeMsg.txt.gz","50ae2d98ed3bad9ddb18dbd495a89e5e10cfb8f7e86932827db29fc41b41f9fa"),
    "EmailEU": ("email-Eu-core-temporal.txt.gz","f6cc93249978e59d1aba111b55ea10ec553917419a3be1210012b5db3580efa6"),
}
HERE = Path(__file__).resolve().parent

def comparisons(records, grouped):
    """Orient each eligible comparison by its path's event roles, before ordering."""
    ids = {}
    groups = []
    by_sender = defaultdict(list)
    for i,(t,u,v) in enumerate(records):
        key=(t,u) if grouped else i
        groups.append(ids.setdefault(key,len(ids)))
        by_sender[u].append((i,v))
    arcs=Counter()
    native2=0
    for i,(t,u,v) in enumerate(records):
        for j,z in by_sender[v]:
            if z==u:
                continue
            assert groups[i]!=groups[j], "Eligible path inside a same-sender group"
            arcs[groups[i],groups[j]]+=1
            later=records[j][0]
            native2+=2*int(t<later)+int(t==later)
    return arcs,groups,native2

def moments(arcs):
    """Return twice the randomization mean and 12 times its variance."""
    difference=Counter()
    divergence=Counter()
    for (a,b),weight in arcs.items():
        assert a!=b
        low,high=sorted((a,b))
        difference[low,high]+=weight if a==low else -weight
        divergence[a]+=weight
        divergence[b]-=weight
    return sum(arcs.values()),sum(x*x for x in difference.values())+sum(x*x for x in divergence.values())

def enumerate_raw(records, grouped=True):
    """Literal path counts in every order; independent of the arc/moment code."""
    keys=[(t,u) if grouped else i for i,(t,u,v) in enumerate(records)]
    labels=list(dict.fromkeys(keys))
    scores=[]
    for sequence in permutations(labels):
        ranks={x:i for i,x in enumerate(sequence)}
        total=sum(1 for i,(_,u,v) in enumerate(records) for j,(_,y,z) in enumerate(records)
                  if v==y and len({u,v,z})==3 and ranks[keys[i]]<ranks[keys[j]])
        scores.append(total)
    n=len(scores)
    mean=Fraction(sum(scores),n)
    var=Fraction(sum(x*x for x in scores),n)-mean**2
    calc=moments(comparisons(records,grouped)[0])
    assert (2*mean,12*var)==calc
    return n

def validate_fixtures():
    # Includes opposing comparisons, both complete and partial cancellation,
    # repeated contacts, a chain, a cycle and disjoint comparisons.
    fixtures=[[],[(0,0,1)],[(0,0,1),(0,0,2),(1,1,2),(1,1,0)],
              [(0,0,1),(0,0,2),(1,1,3),(1,1,4),(1,1,0)],
              [(0,0,1),(0,0,1),(1,1,2),(2,2,3)],
              [(0,0,1),(1,1,2),(2,2,3),(3,3,0)],
              [(0,0,1),(1,1,2),(2,3,4),(3,4,5)]]
    # A single simultaneous send to B and C creates two paths sharing
    # a time group, even when the receiver relays never contact each other.
    branch=[(0,0,1),(0,0,2),(1,1,3),(2,2,4)]
    fixtures.append(branch)
    means=[]
    for seq in permutations((0,1,2)):
        rank={block:i for i,block in enumerate(seq)}
        means.append((int(rank[0]<rank[1]),int(rank[0]<rank[2])))
    cov=Fraction(sum(x*y for x,y in means),6)-Fraction(1,4)
    assert cov==Fraction(1,12)
    balanced=fixtures[2]
    assert sorted(comparisons(balanced,True)[0].values())==[1,1]
    assert moments(comparisons(balanced,True)[0])==(2,0)
    assert sorted(comparisons(fixtures[3],True)[0].values())==[1,2]
    # A fixed finite family: four events chosen with replacement from five
    # contact/time types, including branch, return and repeated-sender types.
    types=[(0,0,1),(0,0,2),(1,1,0),(1,1,2),(2,2,0)]
    from itertools import combinations_with_replacement
    fixtures.extend(list(x) for x in combinations_with_replacement(types,4))
    orders=sum(enumerate_raw(records,g) for records in fixtures for g in (False,True))
    return dict(fixture_tables=len(fixtures),event_and_group_orders=orders,
                tested_complete_and_partial_bidirectional_cancellation=True,
                common_sender_branch_cross_covariance=str(cov))

def review(data,name,localfile,expected_digest,archive):
    path=data/localfile
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    assert digest==expected_digest
    records=[]
    with gzip.open(path,"rt") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            a,b,t=map(int,line.split())
            if a!=b:
                records.append((t,a,b))
    records.sort()
    degree,old_edges=Counter(),Counter()
    counts=Counter()
    sizes=Counter()
    for _,it in groupby(records,lambda e:e[0]//3600):
        stream=list(it)
        indiv,_,native2=comparisons(stream,False)
        bundled,gids,other_native=comparisons(stream,True)
        assert native2==other_native
        m,v=moments(indiv)
        gm,gv=moments(bundled)
        assert m==gm
        hist=Counter(gids)
        sizes.update(hist.values())
        counts.update(dict(occupied_hours=1,positive_pair_hours=int(m>0),
                           hours_with_multi_group=int(max(hist.values())>1),
                           hours_variance_changed=int(v!=gv),hours_group_var_gt=int(gv>v),
                           hours_group_var_lt=int(gv<v),eligible_pairs=m,native2=native2,
                           event_var12=v,group_var12=gv))
        # Uniform sampling is unnecessary for this exact identity check. Take
        # the earliest 24 eligible small hours with a multi-record group per log.
        if m and 2<=len(hist)<=6 and len(stream)<=12 and max(hist.values())>1 and counts["enumerated_hours"]<24:
            counts["enumerated_group_orders"]+=enumerate_raw(stream)
            counts["enumerated_hours"]+=1
        for _,u,w in stream:
            counts["cross_hour_paths"]+=degree[u]-old_edges[w,u]
        for _,u,w in stream:
            degree[w]+=1
            old_edges[u,w]+=1
    assert sum(s*n for s,n in sizes.items())==len(records)
    assert counts["hours_variance_changed"]==counts["hours_group_var_gt"]+counts["hours_group_var_lt"]
    m=counts["eligible_pairs"]; native2=counts["native2"]; k=counts["cross_hour_paths"]
    if archive:
        with (archive/"width_statistics.csv").open(newline="",encoding="utf-8-sig") as f:
            ref=next(r for r in csv.DictReader(f) if r["dataset"]==name and r["width_s"]=="3600")
            assert (m,counts["event_var12"])==(int(ref["m"]),int(ref["var12"]))
        with (archive/"native_replay.csv").open(newline="",encoding="utf-8-sig") as f:
            ref=next(r for r in csv.DictReader(f) if r["dataset"]==name)
            assert native2==2*Fraction(ref["native"])
    for key in ("enumerated_hours","enumerated_group_orders"):
        counts.setdefault(key,0)
    return dict(input_sha256=digest,events=len(records),groups=sum(sizes.values()),
                maximum_group_size=max(sizes),
                size_histogram=dict(sorted(sizes.items())),multi_record_groups=sum(n for s,n in sizes.items() if s>1),
                events_in_multi_record_groups=sum(s*n for s,n in sizes.items() if s>1),**counts,
                same_hour_mean_both=m/2,event_variance=str(Fraction(counts["event_var12"],12)),
                group_variance=str(Fraction(counts["group_var12"],12)),
                group_over_event_variance=counts["group_var12"]/counts["event_var12"],
                same_hour_native_gap_pct=100*(native2-m)/m,
                whole_stream_no_lag_mean=k+m/2,whole_stream_no_lag_native=k+native2/2,
                whole_stream_no_lag_gap_pct=100*(native2-m)/(2*k+m))
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data",required=True,type=Path)
    p.add_argument("--output",default=HERE/"sender_time_sensitivity.json",type=Path)
    p.add_argument("--published-stats",type=Path,help="Optional original structure/results directory for concordance checks")
    args=p.parse_args()
    result={"fixture_check":validate_fixtures(),"compared_with_published_stats":bool(args.published_stats)}
    result["traces"]={name:review(args.data,name,*file,args.published_stats) for name,file in FILES.items()}
    args.output.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    for ds,r in result["traces"].items():
        print(ds,{k:v for k,v in r.items() if k not in ("size_histogram","input_sha256")})
    print(result["fixture_check"])
if __name__=="__main__":
    main()

