"""Count distinct single-bucket contact multisets and their labelled event orders."""

import json
from collections import Counter
from functools import lru_cache
from itertools import combinations_with_replacement, permutations
from math import factorial
from pathlib import Path


def cycle(n):
    return [(u, (u + 1) % n) for u in range(n)]


def covariance_fixtures():
    """Reconstruct the inputs to revision/permutation/verify_permutation_moments.py."""
    for vertices, sizes in [(4, range(6)), (3, (6, 7))]:
        types = list(permutations(range(vertices), 2))
        for n in sizes:
            yield from combinations_with_replacement(types, n)
    for m in range(1, 8):
        yield [(0, 1)] + [(1, 2)] * m
    for n in range(3, 9):
        yield cycle(n)
    yield cycle(3) * 2
    yield [(0, 1), (1, 2), (2, 3)]


@lru_cache(maxsize=None)
def canonical(edges):
    """Lexicographically least sorted directed multiset over all active-vertex labellings."""
    vertices = sorted({v for edge in edges for v in edge})
    index = {v: i for i, v in enumerate(vertices)}
    indexed = [(index[u], index[v]) for u, v in edges]
    return min(
        tuple(sorted((labels[u], labels[v]) for u, v in indexed))
        for labels in permutations(range(len(vertices)))
    )


def class_keys(fixtures):
    return [canonical(tuple(sorted(tuple(edge) for edge in events))) for events in fixtures]


def totals(keys):
    return len(keys), sum(factorial(len(key)) for key in keys)


def main():
    repo = Path(__file__).resolve().parents[2]
    artifact = repo / "artifact/experiments/independent_results.json"
    fixtures = json.loads(artifact.read_text(encoding="utf-8"))["fixtures"]
    oracle = class_keys(row["events"] for row in fixtures)
    sweep = class_keys(covariance_fixtures())
    assert totals(oracle) == (56, 41_388)
    assert totals(sweep) == (7_457, 4_976_781)
    a, b = set(oracle), set(sweep)
    union = a | b
    assert sum(key in b for key in oracle) == 39
    assert (len(a), len(b), len(a & b)) == (45, 513, 30)
    assert totals(union) == (528, 860_948)
    print("Design / configurations / labelled event orders")
    for label, keys in [
        ("Oracle records", oracle), ("Covariance records", sweep),
        ("Oracle classes", a), ("Covariance classes", b),
        ("Shared classes", a & b), ("Union of classes", union),
    ]:
        n, orders = totals(keys)
        print(f"{label}: {n:,} / {orders:,}")
    print("Union by number of events:", sorted(Counter(map(len, union)).items()))


if __name__ == "__main__":
    main()
