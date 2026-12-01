"""Independent exact-order checks on synthetic inputs. Requires Python and NumPy.

Each row of the oracle is one distinct order of labelled event copies. All
comparisons, including those of covariance matrices, use integer arithmetic.
No manuscript code, event logs, or network access is required.
"""

from collections import Counter
from functools import lru_cache
from itertools import combinations_with_replacement, permutations
from math import factorial
from typing import NamedTuple

import numpy as np


@lru_cache(maxsize=None)
def all_ranks(n):
    return np.array(list(permutations(range(n))), dtype=np.int16).reshape(factorial(n), n)


def enumerated_counts(events, vertices):
    """Count all chronological two-hop paths directly in every labelled order."""
    rank = all_ranks(len(events))
    samples = np.zeros((len(rank), vertices), dtype=np.int64)
    comparisons = []
    for first, (u, v) in enumerate(events):
        for second, (b, c) in enumerate(events):
            if v == b and u != c:
                comparisons.append((first, second))
                samples[:, v] += rank[:, first] < rank[:, second]
    return samples, comparisons


class EndpointSummary(NamedTuple):
    pairs_by_relay: np.ndarray
    scaled_cov: np.ndarray
    negative_support: np.ndarray
    squared_imbalance: int
    paired_degree_product: int


def endpoint_summary(events, vertices):
    """Analytical expression to test, derived exclusively from counts of endpoints."""
    out_degree = Counter(u for u, v in events)
    in_degree = Counter(v for u, v in events)
    multiplicity = Counter(events)
    pairs_by_relay = np.zeros(vertices, dtype=np.int64)
    scaled_cov = np.zeros((vertices, vertices), dtype=np.int64)
    support = np.zeros((vertices, vertices), dtype=bool)
    imbalance = paired_product = 0
    for (u, v), copies in multiplicity.items():
        a = out_degree[v] - multiplicity[v, u]
        b = in_degree[u] - multiplicity[v, u]
        pairs_by_relay[v] += copies * a
        scaled_cov[v, v] += copies * (a + a*a)
        scaled_cov[u, u] += copies * b*b
        scaled_cov[u, v] -= copies * a*b
        scaled_cov[v, u] -= copies * a*b
        imbalance += copies * (a-b)**2
        paired_product += copies * a*b
        if a*b > 0:
            support[u, v] = support[v, u] = True
    return EndpointSummary(pairs_by_relay, scaled_cov, support, imbalance, paired_product)


def verify_moments(samples, pairs_by_relay, scaled_cov):
    orders = len(samples)
    assert np.array_equal(2*samples.sum(axis=0), orders*pairs_by_relay)
    centered = 2*samples - pairs_by_relay
    # Compare 3 E[(2X-M)(2X-M)^T] with the proposed expression for 12 Cov(X).
    assert np.array_equal(3*(centered.T @ centered), orders*scaled_cov)


def lower_scaled(m):
    """Smallest possible 12 Var(S) at the given number of eligible pairs."""
    return {1: 3, 2: 4}.get(m, m)


def verify_bucket(events, vertices):
    samples, comparisons = enumerated_counts(events, vertices)
    m = len(comparisons)
    summary = endpoint_summary(events, vertices)
    verify_moments(samples, summary.pairs_by_relay, summary.scaled_cov)
    off_diagonal = summary.scaled_cov.copy()
    np.fill_diagonal(off_diagonal, 0)
    assert np.array_equal(off_diagonal < 0, summary.negative_support)
    assert np.all(off_diagonal <= 0)
    scaled_total = int(summary.scaled_cov.sum())
    scaled_diagonal = int(np.trace(summary.scaled_cov))
    assert m == summary.pairs_by_relay.sum()
    assert 3*m <= len(events)**2
    assert scaled_total == m + summary.squared_imbalance
    assert scaled_diagonal - scaled_total == 2*summary.paired_degree_product
    assert lower_scaled(m) <= scaled_total <= m*(m+2)
    # Optional event-count bound independently derived during this review.
    assert scaled_total <= m*(len(events)+1)
    if m == 2:
        (first, second), (third, fourth) = comparisons
        assert (scaled_total == 4) == (first == fourth or second == third)
    if m >= 3:
        assert (scaled_total == m) == (summary.squared_imbalance == 0)
    return m, scaled_total, scaled_diagonal


def cycle(length):
    return [(vertex, (vertex+1) % length) for vertex in range(length)]


def upper_example(m):
    if m == 0:
        return []
    return [(0, 1)] + [(1, 2)]*m


def lower_example(m):
    if m <= 1:
        return upper_example(m)
    if m == 2:
        return [(0, 1), (1, 2), (2, 3)]
    return cycle(m)


def check_single_buckets():
    buckets = orders = 0
    for vertices, counts in [(4, range(6)), (3, [6, 7])]:
        types = list(permutations(range(vertices), 2))
        for n in counts:
            largest = 0
            for events in combinations_with_replacement(types, n):
                m, _, _ = verify_bucket(events, vertices)
                largest = max(largest, m)
                buckets += 1
                orders += factorial(n)
            assert largest == (n*n)//3
            print(f"{vertices} vertices, {n} event copies: maximum m = {largest}")
    for m in range(1, 8):
        assert verify_bucket(upper_example(m), 3)[:2] == (m, m*(m+2))
        buckets += 1
        orders += factorial(m+1)
    for n in range(3, 9):
        assert verify_bucket(cycle(n), n) == (n, n, 3*n)
        buckets += 1
        orders += factorial(n)
    assert verify_bucket(cycle(3)*2, 3) == (12, 12, 60)
    assert verify_bucket(lower_example(2), 4)[:2] == (2, 4)
    return buckets+2, orders+factorial(6)+factorial(3)


def check_pooled_buckets():
    designs = orders = 0
    for m, k in combinations_with_replacement(range(5), 2):
        for make_example in (lower_example, upper_example):
            first = make_example(m)
            second = make_example(k)
            left, _ = enumerated_counts(first, 4)
            right, _ = enumerated_counts(second, 4)
            # Explicit product probability space of two independent uniform orders.
            samples = (left[:, None, :] + right[None, :, :]).reshape(-1, 4)
            a = endpoint_summary(first, 4)
            b = endpoint_summary(second, 4)
            pooled_cov = a.scaled_cov + b.scaled_cov
            verify_moments(samples, a.pairs_by_relay+b.pairs_by_relay, pooled_cov)
            total = int(pooled_cov.sum())
            inner_lower = lower_scaled(m)+lower_scaled(k)
            inner_upper = m*(m+2)+k*(k+2)
            # All levels of the pooled ratio bound multiplied by 3*(m+k).
            assert m+k <= inner_lower <= total <= inner_upper <= (m+k)*(max(m, k)+2)
            assert total == (inner_lower if make_example == lower_example else inner_upper)
            assert total == m+k+a.squared_imbalance+b.squared_imbalance
            assert int(np.trace(pooled_cov))-total == 2*(a.paired_degree_product+b.paired_degree_product)
            designs += 1
            orders += len(samples)
    return designs, orders


if __name__ == "__main__":
    buckets, orders = check_single_buckets()
    print(f"Single-bucket checks: {buckets:,} inputs, {orders:,} labelled orders.")
    pooled, joint_orders = check_pooled_buckets()
    print(f"Two-bucket checks: {pooled:,} inputs, {joint_orders:,} joint labelled orders.")
    print("All exact integer comparisons passed.")
