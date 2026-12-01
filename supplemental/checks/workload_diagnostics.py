"""Reproduce the workload comparisons from the published CSVs, without retiming."""

import argparse
import csv
from fractions import Fraction
from itertools import combinations
from pathlib import Path
from statistics import correlation


def rows(root, path):
    with (root / path).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def ranks(values):
    """Assign the mean occupied rank to ties (zero-based ranks suffice)."""
    ordered = sorted(values)
    midrank = {
        value: ordered.index(value) + (ordered.count(value) - 1) / 2
        for value in set(ordered)
    }
    return [midrank[value] for value in values]


def held_out_hits(traces, values, winners):
    hits = 0
    for trace in dict.fromkeys(traces):
        training = [(x, won) for name, x, won in zip(traces, values, winners) if name != trace]
        last_loss = max(x for x, won in training if not won)
        first_win = min(x for x, won in training if won)
        threshold = (last_loss + first_win) / 2
        for name, x, won in zip(traces, values, winners):
            if name == trace:
                hits += (x > threshold) == won
    return hits


def kernel_choices(root):
    structure = {
        (r["dataset"], r["width_s"]): r
        for r in rows(root, "analysis/experiments/structure/results/width_statistics.csv")
        if int(r["phase_s"]) == 0
    }
    costs = [r for r in rows(root, "analysis/experiments/daily/derived/daily_summary.csv")
             if r["scope"] == "full"]
    traces = [r["dataset"] for r in costs]
    stats = [structure[r["dataset"], r["width_s"]] for r in costs]
    ratios = [float(r["enumeration_over_endpoint"]) for r in costs]
    metrics = {
        "pairs per retained event": [Fraction(int(r["m"]), int(r["contacts"])) for r in stats],
        "pair-weighted bucket size": [Fraction(int(r["sum_m_squared"]), int(r["m"])) for r in stats],
        "pairs per contributing bucket": [Fraction(int(r["m"]), int(r["positive"])) for r in stats],
    }
    winners = [f > 1 for f in ratios]
    rounded = [round(f, 2) for f in ratios]
    print("Kernel choice: Spearman rho with exact and two-decimal timing ratios, then held-out hits")
    for name, values in metrics.items():
        exact = correlation(ranks(values), ranks(ratios))
        printed = correlation(ranks(values), ranks(rounded))
        print(f"  {name}: {exact:.6f}, {printed:.6f}, {held_out_hits(traces, values, winners)}/{len(costs)}")
    print(f"  Always enumerate: {winners.count(False)}/{len(costs)}")
    for left, right in combinations(metrics, 2):
        print(f"  {left} vs. {right}: {correlation(ranks(metrics[left]), ranks(metrics[right])):.6f}")


def signed_errors(root):
    queries = rows(root, "analysis/experiments/structure/results/query_moments.csv")
    print("Relay-diagonal error (%), relative to exact variance")
    for query in ("all", "contrast", "odd"):
        errors = []
        for r in queries:
            if r["query"] == query:
                variance = int(r["var12"])
                error = Fraction(100 * (int(r["diag12"]) - variance), variance)
                errors.append((error, r["dataset"], r["width_s"]))
        lo, hi = min(errors), max(errors)
        counts = [sum((e > 0) - (e < 0) == sign for e, _, _ in errors) for sign in (-1, 0, 1)]
        print(f"  {query}: under/exact/over {counts}, range {float(lo[0]):+.6f} ({lo[1]}, {lo[2]} s)"
              f" to {float(hi[0]):+.6f} ({hi[1]}, {hi[2]} s)")


def storage(root):
    cases = {}
    for r in rows(root, "supplemental/cost/results/ring_memory.csv"):
        cases.setdefault(r["case"], {})[r["method"]] = r
    print("Synthetic rings: CSR/Python matrix peak allocation")
    for arrangement in ("shared", "disjoint"):
        ratios = [int(methods["csr"]["peak_bytes"]) / int(methods["matrix"]["peak_bytes"])
                  for case, methods in cases.items() if case.endswith("_" + arrangement)]
        print(f"  {arrangement}: {len(ratios)} workloads, {min(ratios):.4f} to {max(ratios):.4f}")
    for case, methods in cases.items():
        if case.endswith("_shared"):
            paired = cases[case.removesuffix("_shared") + "_disjoint"]
            assert methods["cache"]["retained_bytes"] == paired["cache"]["retained_bytes"], case


def margins(root):
    print("Inspection budget, exact and marginal cutoff gaps (variance times 12), replacements")
    for r in rows(root, "supplemental/empirical/results/decision_margins.csv"):
        if int(r["budget"]):
            exact = int(r["exact_boundary12"]) - int(r["next12"])
            marginal = int(r["approx_boundary12"]) - int(r["approx_next12"])
            print(f"  {r['dataset']}: {r['budget']}, {exact}, {marginal}, {r['swaps']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2],
                        help="root of the study repository")
    root = parser.parse_args().root
    kernel_choices(root)
    signed_errors(root)
    storage(root)
    margins(root)
