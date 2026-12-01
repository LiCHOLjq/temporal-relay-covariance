"""Draw the ordering-unit sensitivity figure from the enumerated example and saved results."""
import argparse
import csv
from itertools import permutations
from pathlib import Path
from collections import Counter

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

def distribution(groups):
    histogram = Counter()
    for order in permutations(groups):
        event_order = [event for group in order for event in group]
        count = sum(event_order.index("arrive") < event_order.index(out)
                    for out in ("leave_c", "leave_d"))
        histogram[count] += 1
    return [histogram[k] / sum(histogram.values()) for k in range(3)]

def draw(data, output):
    with data.open(encoding="utf-8-sig", newline="") as stream:
        traces = list(csv.DictReader(stream))
    fig, (left, right) = plt.subplots(1, 2, figsize=(7.15, 2.65),
        gridspec_kw={"width_ratios": [1.05, 1]})
    plt.subplots_adjust(left=.085, right=.98, bottom=.23, top=.82, wspace=.49)
    colors = ["#285a7f", "#bb632a"]
    x = np.arange(3)
    groups = [(("arrive",), ("leave_c",), ("leave_d",)),
              (("arrive",), ("leave_c", "leave_d"))]
    for index, (g, label) in enumerate(zip(groups, ["Event order", "Group order"])):
        left.bar(x+(index-.5)*.35, distribution(g), width=.32, label=label,
                 color=colors[index], hatch="" if index==0 else "//", edgecolor="white", lw=.5)
    left.set_xticks(x, ["0","1","2"])
    left.set_ylim(0,.6); left.set_yticks([0,.25,.5]);left.yaxis.set_major_formatter(PercentFormatter(1,0))
    left.set_xlabel("Realized relay count"); left.set_ylabel("Probability")
    left.legend(loc="upper center", bbox_to_anchor=(.50,-.24), frameon=False, ncol=2, fontsize=8, handlelength=1.0)
    left.set_title("(a)  Three contacts at one relay", fontsize=10, loc="left")
    labels = ["CollegeMsg", "Email EU", "Bitcoin OTC", "Bitcoin Alpha", "MathOverflow"]
    assert [r["dataset"] for r in traces] == ["CollegeMsg", "EmailEU", "BitcoinOTC", "BitcoinAlpha", "MathOverflowA2Q"]
    for y, record in zip(range(4, -1, -1), traces):
        ratio = int(record["grouped12"]) / int(record["original12"])
        right.plot([1, ratio], [y, y], lw=2, color="#8ba3b1")
        right.plot(ratio, y, "D", color=colors[1], markersize=4)
        right.annotate(f"{ratio:.3f}", (ratio,y), xytext=(5,-2),
                       textcoords="offset points", fontsize=8)
    right.axvline(1, ls="--", lw=1, color="#555555", zorder=0)
    right.set_xlim(.88,4.92); right.set_ylim(-.55,4.55)
    right.set_yticks([4,3,2,1,0],labels); right.set_xticks([1,2,3,4])
    right.set_xlabel("Grouped variance / eventwise variance")
    right.set_title("(b)  Hourly all-relay variance", fontsize=10,loc="left")
    for ax in (left,right):
        ax.spines[["top","right"]].set_visible(False)
        ax.tick_params(labelsize=8)
        ax.xaxis.label.set_size(9);ax.yaxis.label.set_size(9)
    fig.savefig(output, bbox_inches="tight", pad_inches=.07, metadata={"Author":None,"Title":"Sensitivity to the ordering unit","CreationDate":None,"ModDate":None})
    plt.close(fig)

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data",type=Path,default=Path(__file__).resolve().parents[1]/"empirical"/"results"/"all_logs.csv")
    parser.add_argument("--output",type=Path,default=Path("ordering_unit.pdf"))
    args=parser.parse_args()
    draw(args.data,args.output)
