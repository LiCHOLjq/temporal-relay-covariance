"""Print the numeric LaTeX rows of Supplementary Tables S8--S10."""
import argparse
import csv
from pathlib import Path


def load(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("table", choices=("real", "rings_matrix", "rings_others"))
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    cases = load(args.directory/"cases.csv")
    by_case = {(r["case"],r["method"]):r for r in load(args.directory/"summary.csv")}
    labels = {"EmailEU":"Email EU", "BitcoinOTC":"Bitcoin OTC", "BitcoinAlpha":"Bitcoin Alpha"}
    methods = ("cache", "directed", "matrix", "csr")
    names = ("Term cache", "Directed cache", "Python matrix", "CSR")
    for case in cases:
        name = case["case"]
        real = case["source"] == "observed"
        if real != (args.table == "real"):
            continue
        if real:
            for i, method in enumerate(methods):
                r = by_case[name,method]
                data = [labels.get(name,name) if i == 0 else "", names[i]]
                data += [f"{float(r[k]):,.2f}" for k in ("build_ms_median","dense_us_median","sparse_us_median")]
                data += [f"{int(r[k])/1024:,.1f}" for k in ("retained_bytes","build_peak_bytes")]
                print(" & ".join(data)+r"\\")
            continue
        label = "S" if case["pooling"] == "shared" else "D"
        data = [f'{int(case["L"]):,}', case["H"],case["multiplicity"],label]
        if args.table == "rings_matrix":
            r = by_case[name,"matrix"]
            data += [f'{int(case[k]):,}' for k in ("N","T")]
            data += [f'{int(case["diagonal"])+int(case["cross"]):,}']
            data += [f"{float(r[k]):,.2f}" for k in ("build_ms_median","dense_us_median","sparse_us_median")]
            data += [f"{int(r[k])/1024:,.1f}" for k in ("retained_bytes","build_peak_bytes")]
        else:
            for method in ("cache","directed","csr"):
                r = by_case[name,method]
                data += [f"{float(r[k]):,.1f}" for k in ("build_ms_median","dense_us_median","sparse_us_median")]
        print(" & ".join(data)+r"\\")


if __name__ == "__main__":
    main()
