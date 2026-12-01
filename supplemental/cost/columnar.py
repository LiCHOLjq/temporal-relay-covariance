"""Compare a bulk Arrow-to-DuckDB load with the bucket-local event index."""
import argparse
import gc
import json
import sys
from pathlib import Path

import duckdb
import pyarrow as pa

import compare


def bulk_load(bins,ranks):
    db=duckdb.connect(config={"threads":1})
    columns=[[] for _ in range(4)]
    for h,(edges,times) in enumerate(zip(bins,ranks)):
        if len(edges)<2:continue
        for (u,v),t in zip(edges,times):
            columns[0].append(h)
            columns[1].append(t)
            columns[2].append(u)
            columns[3].append(v)
    table=pa.table({k:pa.array(xs,type=pa.int32()) for k,xs in zip(("h","t","u","v"),columns)})
    db.register("contacts",table)
    db.execute("CREATE TABLE ev AS SELECT row_number() OVER () AS id,* FROM contacts")
    db.unregister("contacts")
    return db


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lib",type=Path,required=True)
    p.add_argument("--performance",type=Path)
    p.add_argument("--data",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    if any(args.out.iterdir()):p.error("use an empty output directory")
    sys.path[:0]=[str(args.lib.resolve()),str((args.performance or args.lib).resolve())]
    import scaling
    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    cpu,_=scaling.select_cpu(None)
    rows=[]
    for name,(f,sha) in scaling.FILES.items():
        assert scaling.digest(args.data/f)==sha
        bins,ranks,V=compare.read(args.data/f)
        expected=compare.moments(bins,ranks)
        for rep in range(-1,4):
            methods=("index","duckdb_arrow") if rep%2==0 else ("duckdb_arrow","index")
            for pos,method in enumerate(methods,1):
                gc.collect()
                t=compare.clock()
                if method=="duckdb_arrow": db=bulk_load(bins,ranks)
                build=compare.clock()-t if method=="duckdb_arrow" else 0
                t=compare.clock()
                if method=="index":out=compare.moments(bins,ranks)
                else:out=tuple(map(int,db.execute(compare.SQL).fetchone()))
                ev=compare.clock()-t
                assert expected==out
                if rep>=0:
                    rows.append(dict(trace=name,trial=rep+1,position=pos,method=method,build_ns=build,eval_ns=ev,
                                     pairs=out[0],native2=out[1],mean2=out[2],var12=out[3]))
                if method=="duckdb_arrow":db.close()
    compare.dump(args.out/"columnar_trials.csv",rows)
    (args.out/"columnar_environment.json").write_text(json.dumps(dict(cpu=cpu,pyarrow=pa.__version__,
        duckdb=duckdb.__version__,code_sha256=scaling.digest(Path(__file__)),
        shared_code_sha256=scaling.digest(Path(compare.__file__))),indent=2)+"\n")


if __name__=="__main__":
    main()
