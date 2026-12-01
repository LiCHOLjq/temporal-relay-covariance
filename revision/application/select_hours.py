"""Budgeted selection of evaluation hours. See selection_protocol.md."""
import argparse
import csv
import gzip
import hashlib
import json
from collections import Counter
from decimal import Decimal
from itertools import groupby
from pathlib import Path

FILES = {
    "CollegeMsg": ("CollegeMsg.txt.gz", "50ae2d98ed3bad9ddb18dbd495a89e5e10cfb8f7e86932827db29fc41b41f9fa"),
    "EmailEU": ("email-Eu-core-temporal.txt.gz", "f6cc93249978e59d1aba111b55ea10ec553917419a3be1210012b5db3580efa6"),
    "BitcoinOTC": ("soc-sign-bitcoinotc.csv.gz", "6424ac981dad3a019f697fc1b9fcd85c19d8d9f039797758e9ffb6fea100c373"),
    "BitcoinAlpha": ("soc-sign-bitcoinalpha.csv.gz", "3a178611b9c2f39c9a0dc75936f28557317f1733319b49da4838232b3757cd76"),
    "MathOverflowA2Q": ("sx-mathoverflow-a2q.txt.gz", "1e160dcd3e685f7467f4869451899bae0299016080ae994895a900b57812ca78"),
}


def read_hours(path, digest):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
    events = []
    with gzip.open(path, "rt") as rows:
        for row in rows:
            if row.startswith("#") or not row.strip():
                continue
            fields = row.replace(",", " ").split()
            u, v = map(int, fields[:2])
            if u != v:
                hour = int(Decimal(fields[-1]) // 3600)
                events.append((hour, u, v))
    return sorted(events)


def moments(rows, roles):
    """Return exact variance numerators for senders, receivers, and their difference."""
    multiplicities = Counter((u, v) for _, u, v in rows)
    outgoing, incoming = Counter(), Counter()
    for (u, v), count in multiplicities.items():
        outgoing[u] += count
        incoming[v] += count
    sums = [0, 0, 0]
    for (u, v), count in multiplicities.items():
        a = outgoing[v] - multiplicities[v, u]
        b = incoming[u] - multiplicities[v, u]
        ru, rv = roles.get(u, 0), roles.get(v, 0)
        for i, (wu, wv) in enumerate(((ru > 0, rv > 0), (ru < 0, rv < 0), (ru, rv))):
            sums[i] += count * (a * wv**2 + (a * wv - b * wu)**2)
    assert sums[2] >= sums[0] + sums[1]
    return sums


def select(rows, field, budget):
    ranked = sorted(rows, key=lambda r: (-r[field], r["hour"]))
    selected = {r["hour"] for r in ranked[:budget]}
    if budget == 0:
        return selected, 0, 0
    threshold = ranked[budget - 1][field]
    return selected, sum(r[field] == threshold for r in ranked), sum(
        r[field] == threshold for r in ranked[:budget])


def analyze(name, events, reference):
    cutoff = events[len(events) // 2][0]
    balances = Counter()
    end = next(i for i, e in enumerate(events) if e[0] == cutoff)
    for _, u, v in events[:end]:
        balances[u] += 1
        balances[v] -= 1
    roles = {v: (x > 0) - (x < 0) for v, x in balances.items()}
    sums = [0, 0, 0]
    eligible = []
    occupied = 0
    for hour, rows in groupby(events[end:], key=lambda e: e[0]):
        occupied += 1
        s, r, d = moments(rows, roles)
        sums = [t + x for t, x in zip(sums, (s, r, d))]
        if min(s, r) > 0:
            eligible.append(dict(dataset=name, hour=hour, sender_var12=s, receiver_var12=r,
                                 exact_var12=d, approx_var12=s+r))
    if reference:
        expected = reference[name]
        assert [cutoff, end, len(events)-end, *sums] == [
            expected[k] for k in ("cutoff_hour", "history_events", "evaluation_events",
                                  "sender_var12", "receiver_var12", "contrast_var12")]
    budget = (len(eligible) + 9) // 10
    opt, opt_ties, opt_ties_used = select(eligible, "exact_var12", budget)
    approx, approx_ties, approx_ties_used = select(eligible, "approx_var12", budget)
    for row in eligible:
        row["exact_selected"] = int(row["hour"] in opt)
        row["approx_selected"] = int(row["hour"] in approx)
    total = sum(row["exact_var12"] for row in eligible)
    opt_sum, approx_sum = (sum(row["exact_var12"] for row in eligible if row[key])
                           for key in ("exact_selected", "approx_selected"))
    assert total >= opt_sum >= approx_sum
    overlap = len(opt & approx)
    assert len(opt) == len(approx) == budget
    return dict(dataset=name, cutoff_hour=cutoff, history_events=end,
                evaluation_events=len(events)-end, evaluation_hours=occupied,
                sender_var12=sums[0], receiver_var12=sums[1], contrast_var12=sums[2],
                eligible=len(eligible), budget=budget, overlap=overlap, replacements=budget-overlap,
                eligible_exact_var12=total, optimum_var12=opt_sum, captured_approx_var12=approx_sum,
                optimum_coverage_pct=100*opt_sum/total if total else None,
                approx_coverage_pct=100*approx_sum/total if total else None,
                loss_pct_optimum=100*(opt_sum-approx_sum)/opt_sum if opt_sum else None,
                exact_cutoff_ties=opt_ties, exact_ties_used=opt_ties_used,
                approx_cutoff_ties=approx_ties, approx_ties_used=approx_ties_used), eligible


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--reference", type=Path, help="Archived role_contrast.json, for concordance")
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent / "results")
    args = parser.parse_args()
    reference = json.loads(args.reference.read_text()) if args.reference else None
    args.out.mkdir(parents=True, exist_ok=True)
    results, windows = [], []
    for name, (filename, digest) in FILES.items():
        row, eligible = analyze(name, read_hours(args.data / filename, digest), reference)
        results.append(row)
        windows.extend(eligible)
    write_csv(args.out / "budget_summary.csv", results)
    write_csv(args.out / "budget_windows.csv", windows)


if __name__ == "__main__":
    main()
