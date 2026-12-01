"""Emit the 45 primary moments or all 60 offset results as LaTeX rows."""
import argparse
import csv
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("table",choices=["moments","phases"])
    p.add_argument("--structure",type=Path,required=True)
    args=p.parse_args()
    name="query_moments.csv" if args.table=="moments" else "phase_statistics.csv"
    with (args.structure/name).open(newline="") as stream:
        rows=list(csv.DictReader(stream))
    ds=dict(CollegeMsg="CollegeMsg",EmailEU="Email EU",BitcoinOTC="Bitcoin OTC",
            BitcoinAlpha="Bitcoin Alpha",MathOverflowA2Q="MathOverflow")
    widths={60:"min",3600:"h",86400:"d"}
    def display(cols):
        print(" & ".join(map(str,cols))+r"\\")
    if args.table=="moments":
        assert len({(r["dataset"],r["width_s"],r["query"]) for r in rows})==45==len(rows)
        for r in rows:
            show=r["query"]=="all"
            display([ds[r["dataset"]] if show and r["width_s"]=="60" else "",
                widths[int(r["width_s"])] if show else "",r["query"],
                *[f"{int(r[k]):,}" for k in ("mean2","var12","pair12","diag12")]])
    else:
        lookup={(r["dataset"],int(r["width_s"]),int(r["phase_s"])):r for r in rows}
        assert len(lookup)==60==len(rows)
        for name,label in ds.items():
            for width,wlabel in widths.items():
                for i in (0,1):
                    cols=[label if width==60 and i==0 else "",wlabel if i==0 else ""]
                    for shift in (i,i+2):
                        r=lookup[name,width,width*shift//4]
                        cols+=["$"+["0","1/4","1/2","3/4"][shift]+"$",
                               *[f"{int(r[k]):,}" for k in ("m","var12","diag12")],
                               f"{int(r['pair12'])/int(r['var12']):.3f}"]
                    display(cols)

if __name__=="__main__":
    main()
