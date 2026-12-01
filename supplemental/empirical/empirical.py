"""Exact hourly grouping effects, cross-bucket offsets, and selection diagnostics."""
import argparse
import csv
import gzip
import hashlib
import json
from collections import Counter, defaultdict
from decimal import Decimal
from itertools import groupby
from pathlib import Path

def write(path, records):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, list(records[0]))
        writer.writeheader()
        writer.writerows(records)

def by_hour(path):
    records = []
    with gzip.open(path, "rt") as stream:
        for line in stream:
            if line.startswith("#") or not line.strip():
                continue
            fields = line.replace(",", " ").split()
            u, v = map(int, fields[:2])
            if u != v:
                t = Decimal(fields[-1])
                records.append((int(t // 3600), t, u, v))
    return groupby(sorted(records), key=lambda e: e[0])

def grouped(name, path):
    total = Counter()
    historical_in, historical_type = Counter(), Counter()
    changed = []
    for h, group in by_hour(path):
        events = list(group)
        senders = defaultdict(list)
        ids = {}
        b = []
        for i, (_, t, u, v) in enumerate(events):
            senders[u].append((i,v))
            b.append(ids.setdefault((t,u),len(ids)))
            total["cross_hour"] += historical_in[u] - historical_type[v,u]
        for _, _, u, v in events:
            historical_in[v] += 1
            historical_type[u,v] += 1
        sizes = Counter(b)
        g = [0] * len(events)
        arcs = Counter()
        pairs = 0
        for i, (_, ti, u, v) in enumerate(events):
            for j, z in senders[v]:
                if z == u:
                    continue
                assert b[i] != b[j]
                pairs += 1
                g[i] += 1
                g[j] -= 1
                arcs[b[i],b[j]] += 1
        D, net = Counter(), Counter()
        for (p,q), n in arcs.items():
            D[p] += n
            D[q] -= n
            net[min(p,q),max(p,q)] += n if p < q else -n
        individual = pairs + sum(x*x for x in g)
        grouped_var = sum(d*d for d in net.values()) + sum(d*d for d in D.values())
        # Partition the difference into co-oriented arc collisions, opposite
        # arc collisions, and within-block cross-products of event imbalances.
        same = sum(n*(n-1) for n in arcs.values())
        opposite = -2*sum(n*arcs[q,p] for (p,q),n in arcs.items() if p<q)
        divergence = sum(d*d for d in D.values()) - sum(x*x for x in g)
        assert same + opposite + divergence == grouped_var-individual
        if grouped_var != individual:
            changed.append(dict(dataset=name,hour=h,delta12=grouped_var-individual,
                                cooriented12=same,opposed12=opposite,imbalance12=divergence))
        total.update(dict(records=len(events),blocks=len(sizes),multi_groups=sum(n>1 for n in sizes.values()),
                          affected=sum(n for n in sizes.values() if n>1),positive_hours=int(pairs>0),
                          m=pairs,original12=individual,grouped12=grouped_var,
                          higher=int(grouped_var>individual),lower=int(grouped_var<individual)))
    row = {k:total[k] for k in ("records","blocks","multi_groups","affected","positive_hours","higher","lower",
                                 "m","original12","grouped12","cross_hour")}
    return dict(dataset=name,**row), changed

def decisions(path):
    with path.open(newline="") as f:
        windows=list(csv.DictReader(f))
    result=[]
    for name in ("CollegeMsg","EmailEU","BitcoinOTC","BitcoinAlpha","MathOverflowA2Q"):
        rows=[(int(r["exact_var12"]),int(r["approx_var12"]),int(r["hour"])) for r in windows if r["dataset"]==name]
        budget=(len(rows)+9)//10
        exact=sorted(rows,key=lambda r:(-r[0],r[2]))
        approx=sorted(rows,key=lambda r:(-r[1],r[2]))
        keep=set(exact[:budget]); alt=set(approx[:budget])
        result.append(dict(dataset=name,eligible=len(rows),budget=budget,swaps=len(keep-alt),
            exact_boundary12=exact[budget-1][0] if budget else None,
            next12=exact[budget][0] if budget<len(rows) else None,
            approx_boundary12=approx[budget-1][1] if budget else None,
            approx_next12=approx[budget][1] if budget<len(rows) else None,
            optimum12=sum(r[0] for r in keep),net_loss12=sum(r[0] for r in keep-alt)-sum(r[0] for r in alt-keep),
            loss_in_set_pct=100*len(keep-alt)/budget if budget else None))
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data",type=Path,required=True)
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--widths",type=Path,required=True)
    p.add_argument("--windows",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    args.out.mkdir(exist_ok=True,parents=True)
    names=dict(CollegeMsg="CollegeMsg.txt.gz",EmailEU="email-Eu-core-temporal.txt.gz",BitcoinOTC="soc-sign-bitcoinotc.csv.gz",
               BitcoinAlpha="soc-sign-bitcoinalpha.csv.gz",MathOverflowA2Q="sx-mathoverflow-a2q.txt.gz")
    checks={Path(r["path"]).name:r["sha256"] for r in json.loads(args.manifest.read_bytes())}
    with args.widths.open(newline="") as f:
        reference={r["dataset"]:r for r in csv.DictReader(f) if r["width_s"]=="3600"}
    groups=[]; annotations=[]
    for name, filename in names.items():
        path=args.data/filename
        assert hashlib.sha256(path.read_bytes()).hexdigest()==checks[filename]
        r, delta=grouped(name,path)
        ref=reference[name]
        assert (r["m"],r["original12"],r["positive_hours"],r["records"])==tuple(int(ref[k]) for k in ("m","var12","positive","contacts"))
        groups.append(r);annotations.extend(delta)
    write(args.out/"all_logs.csv",groups)
    write(args.out/"changed_hours.csv",annotations)
    write(args.out/"decision_margins.csv",decisions(args.windows))

if __name__=="__main__":
    main()
