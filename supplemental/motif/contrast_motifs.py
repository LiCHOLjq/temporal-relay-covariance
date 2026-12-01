"""Compare exact relay counts to the unmodified TemporalRI command-line matcher."""
import argparse
from collections import Counter, defaultdict
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from itertools import permutations
from pathlib import Path
import gzip
import json
import re
import subprocess
import tempfile

JAR_DIGEST = "e59b69cb37efd758ca5eed8ee599f66663dcd2befca0c69cd4ecfbbc6e958733"
FILES = {
    "CollegeMsg": "CollegeMsg.txt.gz",
    "Email EU": "email-Eu-core-temporal.txt.gz",
    "Bitcoin OTC": "soc-sign-bitcoinotc.csv.gz",
    "Bitcoin Alpha": "soc-sign-bitcoinalpha.csv.gz",
    "MathOverflow": "sx-mathoverflow-a2q.txt.gz",
}

def count_order(events):
    """Incoming prefix degree less the reverse endpoint multiplicity."""
    entered, pair = Counter(), Counter()
    count = 0
    for u,v in events:
        count += entered[u]-pair[v,u]
        entered[v] += 1
        pair[u,v] += 1
    return count

def target(path, buckets):
    edges, offsets = [], {}
    for h, bucket in enumerate(buckets):
        for rank,(u,v) in enumerate(bucket,1):
            a=offsets.setdefault((h,u),len(offsets))
            b=offsets.setdefault((h,v),len(offsets))
            edges.append(f"{a}\t{b}\t{rank}:1\n")
    with path.open("w",encoding="ascii") as f:
        f.write(str(len(offsets))+"\n")
        f.writelines(f"{i}\t1\n" for i in range(len(offsets)))
        f.writelines(edges)
    return {i:k for k,i in offsets.items()}

def match(args, directory, buckets, dump=False):
    names=target(directory/"events.txt",buckets)
    cmd=[args.java,"-Xmx2g","-jar",str(args.jar.resolve()),"-t","events.txt","-q","query.txt"]
    if dump: cmd+=["-o"]
    run=subprocess.run(cmd,cwd=directory,capture_output=True,text=True,check=True)
    found=int(re.search(r"Occurrences found: (\d+)",run.stdout)[1])
    if not dump:return found
    by_order=[Counter() for _ in buckets]
    for line in run.stdout.splitlines():
        if line.startswith("("):
            arc_text=line.split("\t")[-1]
            arcs=sorted((int(u),int(v),int(t)) for u,v,t in re.findall(r"\((\d+),(\d+),(\d+):\d+\)",arc_text))
            assert len(arcs)==2
            first,second=sorted(arcs,key=lambda e:e[2])
            assert first[1]==second[0]
            h,relay=names[first[1]]
            by_order[h][relay]+=1
    assert sum(sum(r.values()) for r in by_order)==found
    return by_order

def small_cases(args,directory):
    cases={"chain":[(0,1),(1,2),(2,3)],"cycle":[(0,1),(1,2),(2,0)],
           "fan":[(0,1),(1,2),(1,3),(1,4)],
           "parallel and reverse":[(0,1),(0,1),(1,0),(1,2),(2,3),(3,1)]}
    output={}
    for name,edges in cases.items():
        orders=list(permutations(edges))
        rows=match(args,directory,orders,True)
        vertices=sorted({i for e in edges for i in e})
        ecounts=Counter(edges)
        out=Counter(u for u,v in edges); inc=Counter(v for u,v in edges)
        mean2=Counter(); matrix=Counter()
        for u,v in edges:
            a,b=out[v]-ecounts[v,u],inc[u]-ecounts[v,u]
            mean2[v]+=a
            matrix[v,v]+=a+a*a
            matrix[u,u]+=b*b
            matrix[u,v]-=a*b
            matrix[v,u]-=a*b
        for u in vertices:
            assert Fraction(sum(r[u] for r in rows),len(rows))==Fraction(mean2[u],2)
            for v in vertices:
                product=Fraction(sum(r[u]*r[v] for r in rows),len(rows))
                assert product-Fraction(mean2[u]*mean2[v],4)==Fraction(matrix[u,v],12)
        output[name]={"orders":len(rows),"relay_coordinates":len(vertices)}
    return output

def real_cases(args,directory):
    output={}
    for name,filename in FILES.items():
        hours=defaultdict(list)
        with gzip.open(args.data/filename,"rt") as f:
            for i,l in enumerate(f):
                if not l.strip() or l.startswith("#"):continue
                parts=l.replace(","," ").split()
                u,v=map(int,parts[:2]);t=Decimal(parts[-1])
                if u!=v:hours[int(t//3600)].append((t,i,u,v))
        ids=sorted(hours,key=lambda h:(-len(hours[h]),h))[:32]
        orders=lambda sign:[[(u,v) for t,i,u,v in sorted(hours[h],key=lambda r:(r[0],sign*r[1]))] for h in ids]
        forward=orders(1);tie_reverse=orders(-1)
        counts=[]
        for bs in (forward,tie_reverse,[list(reversed(b)) for b in forward]):
            oracle=match(args,directory,bs)
            assert oracle==sum(count_order(b) for b in bs)
            counts.append(oracle)
        m=0
        for bucket in forward:
            counts_type=Counter(bucket);out=Counter(u for u,v in bucket)
            m+=sum(out[v]-counts_type[v,u] for u,v in bucket)
        assert counts[0]+counts[2]==m
        output[name]={"hours":len(ids),"events":sum(map(len,forward)),"eligible_pairs":m,
                      "tie_forward":counts[0],"tie_backward":counts[1],"reverse_order":counts[2],
                      "native_half_credit_x2":counts[0]+counts[1]}
    return output

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jar",type=Path,required=True)
    parser.add_argument("--java",default="java")
    parser.add_argument("--data",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    assert sha256(args.jar.read_bytes()).hexdigest()==JAR_DIGEST
    with tempfile.TemporaryDirectory() as work:
        directory=Path(work)
        target(directory/"query.txt",[[(0,1),(1,2)]])
        results={"jar_sha256":JAR_DIGEST,"fixtures":small_cases(args,directory),
                 "observed":real_cases(args,directory)}
    args.out.write_text(json.dumps(results,indent=2)+"\n",encoding="utf8")

if __name__=="__main__":
    main()
