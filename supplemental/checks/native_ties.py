"""Verify native ties and the three published matcher counts on the 32 busiest hours.

From the extracted study repository root:
    python supplemental/checks/native_ties.py --data artifact/experiments/data

No matcher executable is needed to check its stored output.
"""
import argparse
import csv
from collections import defaultdict
from itertools import groupby
import json
from pathlib import Path
import sys


def busiest_hours(buckets):
    return sorted(buckets, key=lambda hour: (-len(buckets[hour]), hour))[:32]


def check_trace(path, reference, benchmark, structure, matcher):
    # The structure loader preserves every native decimal digit as integer
    # ticks. Its endpoint sort within ties is immaterial for strict comparisons.
    ticks, scale, _ = structure.read_times(path)
    exact = defaultdict(list)
    for t, u, v in ticks:
        if u != v:
            exact[t // (3600 * scale)].append((t, u, v))
    hours = busiest_hours(exact)
    early = late = tied = 0
    for hour in hours:
        a, b, c = structure.ordered_native(exact[hour])
        early += a
        late += b
        tied += c

    # The primary loader's stable time sort preserves file order within ties.
    # Check that converting the released timestamps to floats merges no
    # distinct values before using that order for F and T.
    native_times = {t for t, u, v in ticks if u != v}
    float_to_tick = {t / scale: t for t in native_times}
    if len(float_to_tick) != len(native_times):
        raise ValueError(f"{path.name}: two native times collapse in the primary loader")
    stable = defaultdict(list)
    events, _ = benchmark.load(path)
    for t, u, v in events:
        tick = float_to_tick[t]
        stable[tick // (3600 * scale)].append((tick, u, v))
    if busiest_hours(stable) != hours:
        raise ValueError(f"{path.name}: the loaders selected different hours")

    forward = tie_reverse = reverse = 0
    for hour in hours:
        records = stable[hour]
        if sorted(records) != exact[hour]:
            raise ValueError(f"{path.name}: contact multisets differ in hour {hour}")
        ordered = [(u, v) for _, u, v in records]
        tie_reversed = []
        for _, group in groupby(records, key=lambda e: e[0]):
            tie_reversed.extend(reversed([(u, v) for _, u, v in group]))
        forward += matcher.count_order(ordered)
        tie_reverse += matcher.count_order(tie_reversed)
        reverse += matcher.count_order(reversed(ordered))

    observed = dict(hours=len(hours), events=sum(len(exact[h]) for h in hours),
                    eligible_pairs=early+late+tied, tie_forward=forward,
                    tie_backward=tie_reverse, reverse_order=reverse,
                    native_half_credit_x2=2*early+tied)
    if observed != reference or forward + tie_reverse != 2*early + tied or tie_reverse - reverse != early - late:
        raise ValueError(f"{path.name}: native counts disagree with the stored matcher output or order identities")
    return dict(strictly_earlier=early, strictly_later=late, native_ties=tied, **observed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True, help="Directory of the five original SNAP .gz files")
    args = parser.parse_args()
    root = Path.cwd()
    motif = root / "supplemental" / "motif"
    sys.path[:0] = [str(motif), str(root / "artifact/experiments"),
                    str(root / "analysis/experiments/structure")]
    import benchmark
    import contrast_motifs
    import structure

    stored = json.loads((motif / "counts.json").read_text(encoding="utf-8"))["observed"]
    if set(stored) != set(contrast_motifs.FILES):
        raise ValueError("The reference and matcher trace lists differ")
    rows = [dict(trace=name, **check_trace(args.data / filename, stored[name], benchmark, structure, contrast_motifs))
            for name, filename in contrast_motifs.FILES.items()]
    writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    main()
