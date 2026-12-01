"""Print new supplementary table rows from the checked summaries."""
import csv
import sys
from pathlib import Path


def run(folder, table):
    def rows(name):
        with (folder/(name+".csv")).open(newline="") as f:
            return list(csv.DictReader(f))
    def line(items):
        print(" & ".join(map(str,items))+r"\\")
    def trace(name):
        return {"EmailEU":"Email EU","BitcoinAlpha":"Bitcoin Alpha","BitcoinOTC":"Bitcoin OTC"}.get(name,name)
    if table=="external":
        s=rows("external_summary")
        anchor={r["trace"]:r for r in rows("endpoint_summary")}
        columns={(r["trace"],r["method"]):r for r in rows("columnar_summary")}
        for name in dict.fromkeys(r["trace"] for r in s):
            methods={r["method"]:r for r in s if r["trace"]==name}
            data=[trace(name)]
            for m,f in (("index","total_ms"),("networkx","build_ms"),("networkx","eval_ms"),
                        ("networkx","total_ms")):
                data.append(f"{float(methods[m][f]):,.1f}")
            data.extend(f"{float(anchor[name][f]):,.1f}" for f in ("index_ms","endpoint_ms"))
            data.append(f"{float(columns[name,'index']['total_ms']):,.1f}")
            data.extend(f"{float(columns[name,'duckdb_arrow'][f]):,.1f}" for f in ("build_ms","eval_ms","total_ms"))
            line(data)
    elif table=="batch":
        for r in rows("batch_summary"):
            data=[trace(r["trace"]), "Python" if r["method"]=="matrix" else "CSR"]
            data += [f"{float(r[f]):,.2f}" for f in ("build_ms","enum_query_ms","query_us")]
            data += [r["enumerate_cross"], r["cache_cross"]]
            data += [f"{float(r[f]):,.2f}" for f in ("enumerate_eval_factor","enumerate_factor","cache_factor")]
            data += [f'{100*float(r["build_share"]):.1f}']
            line(data)
    elif table=="memory":
        s=rows("ring_memory")
        for case in dict.fromkeys(r["case"] for r in s):
            _,L,H,n,kind=case.split("_")
            data=[L,H,n,kind[0].upper()]
            for m in ("cache","directed","matrix","csr"):
                r=next(x for x in s if x["case"]==case and x["method"]==m)
                data.extend(f"{int(r[f])/1024:,.1f}" for f in ("retained_bytes","peak_bytes"))
            line(data)
    else:
        raise ValueError(table)


if __name__=="__main__":
    run(Path(sys.argv[1]),sys.argv[2])
