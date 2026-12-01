"""Check the selection file against literal eligible-path enumeration."""
import argparse
import csv
import json
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

from select_hours import FILES, read_hours


def enumerate_scores(events, balances):
    by_sender = defaultdict(list)
    for j, (_, u, v) in enumerate(events):
        by_sender[u].append((j, v))
    gradients = [[0] * len(events) for _ in range(3)]
    masses = [0, 0, 0]
    for i, (_, u, v) in enumerate(events):
        for j, z in by_sender[v]:
            if u == z:
                continue
            send = int(balances[v] > 0)
            receive = int(balances[v] < 0)
            for t, weight in enumerate((send, receive, send - receive)):
                masses[t] += weight * weight
                gradients[t][i] += weight
                gradients[t][j] -= weight
    return tuple(m + sum(d * d for d in g) for m, g in zip(masses, gradients))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--data", type=Path, required=True)
    cli.add_argument("--results", type=Path, required=True)
    args = cli.parse_args()
    with (args.results / "budget_windows.csv").open(newline="") as stream:
        windows = {(row["dataset"], int(row["hour"])): row for row in csv.DictReader(stream)}
    with (args.results / "budget_summary.csv").open(newline="") as stream:
        summaries = {row["dataset"]: row for row in csv.DictReader(stream)}
    report = {}
    for dataset, (filename, digest) in FILES.items():
        events = read_hours(args.data / filename, digest)
        split = events[len(events) // 2][0]
        balance = Counter()
        observed = {}
        checked = 0
        for hour, stream in groupby(events, key=lambda e: e[0]):
            if hour < split:
                for _, u, v in stream:
                    balance[u] += 1
                    balance[v] -= 1
                continue
            checked += 1
            send, receive, diff = enumerate_scores(list(stream), balance)
            row = windows.get((dataset, hour))
            assert bool(row) == (send > 0 and receive > 0)
            if row:
                assert (send, receive, diff, send + receive) == tuple(
                    int(row[k]) for k in ("sender_var12", "receiver_var12", "exact_var12", "approx_var12"))
                observed[hour] = (diff, send + receive)
        eligible = len(observed)
        budget = (eligible + 9) // 10
        assert (eligible, checked, budget) == tuple(
            int(summaries[dataset][k]) for k in ("eligible", "evaluation_hours", "budget"))
        chosen = []
        for column, flag in enumerate(("exact_selected", "approx_selected")):
            ranked = sorted(observed, key=lambda h: (observed[h][column], -h), reverse=True)
            chosen.append(set(ranked[:budget]))
            assert chosen[-1] == {h for h in observed if int(windows[dataset,h][flag])}
        exact_total = sum(x[0] for x in observed.values())
        exact_best, exact_approx = [sum(observed[h][0] for h in selected) for selected in chosen]
        assert (exact_total, exact_best, exact_approx, len(chosen[0] & chosen[1])) == tuple(
            int(summaries[dataset][k]) for k in ("eligible_exact_var12", "optimum_var12",
                                                 "captured_approx_var12", "overlap"))
        report[dataset] = dict(occupied_evaluation_hours_checked=checked, eligible_hours_checked=eligible)
    assert len(windows) == sum(r["eligible_hours_checked"] for r in report.values())
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
