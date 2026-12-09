#!/usr/bin/env python3
"""Exact 0/1 knapsack solver — 0/1 Knapsack Blitz (make.fun).

Reads one batch of cases from /input/<id>.in, writes one answer per case
to /output/<id>.out. Python 3.13, standard library only.

Per case the solver picks the cheapest exact method the case admits:
  * every usable item fits -> sum of values
  * DP over capacities (n * W small)
  * DP over values (n * total value small)
  * meet in the middle (n small)
  * Pareto-frontier (sparse) DP, otherwise
Items are first filtered (weight > W, value 0) and reduced by the safe
per-weight cap: at most W // w items of weight w can ever be taken, so
only the highest-value ones of each weight are kept.
"""

import bisect
import os
import sys


def cap_dp(items, W):
    """DP over capacities: dp[c] = max value with weight <= c."""
    dp = [0] * (W + 1)
    for w, v in items:
        shifted = [x + v for x in dp[:W + 1 - w]]
        dp[w:] = list(map(max, dp[w:], shifted))
    return dp[W]


def val_dp(items, V, W):
    """DP over values: dp[v] = min weight achieving value v."""
    INF = W + 1
    dp = [INF] * (V + 1)
    dp[0] = 0
    for w, v in items:
        shifted = [x + w for x in dp[:V + 1 - v]]
        dp[v:] = list(map(min, dp[v:], shifted))
    for v in range(V, -1, -1):
        if dp[v] <= W:
            return v
    return 0


def mitm(items, W):
    """Meet in the middle: enumerate both halves, bisect for the best pair."""
    h = len(items) // 2
    left = [(0, 0)]
    for w, v in items[:h]:
        left += [(sw + w, sv + v) for sw, sv in left if sw + w <= W]
    right = [(0, 0)]
    for w, v in items[h:]:
        right += [(sw + w, sv + v) for sw, sv in right if sw + w <= W]
    right.sort()
    rw = []
    rv = []
    best = -1
    for w, v in right:
        if v > best:
            best = v
            rw.append(w)
            rv.append(v)
    ans = 0
    for w, v in left:
        i = bisect.bisect_right(rw, W - w) - 1
        if i >= 0:
            t = v + rv[i]
            if t > ans:
                ans = t
    return ans


class _FrontierTooBig(Exception):
    pass


def frontier(items, W, limit=5000):
    """Pareto-frontier DP: keep only (weight, value) pairs no other beats.

    Invariant: at most one pair per weight (the max value at that weight),
    with strictly increasing values as weight grows. The one-pair-per-
    weight rule is essential: without it, many subsets sharing a weight
    with different values all survive the scan and the list explodes.

    The frontier stays small (a few hundred pairs) on random data, but
    when value tracks weight closely (e.g. value ~= weight / 1000) it
    grows past 20,000 pairs; the limit aborts that case so the caller can
    fall back to meet-in-the-middle. Legit cases in this bounty peak at
    ~1,700 pairs, so 5,000 leaves a wide margin on both sides.
    """
    pairs = [(0, 0)]
    for w, v in items:
        cand = [(pw + w, pv + v) for pw, pv in pairs if pw + w <= W]
        if not cand:
            continue
        merged = sorted(pairs + cand)
        new_pairs = []
        best = -1
        i = 0
        m = len(merged)
        while i < m:
            w2 = merged[i][0]
            j = i
            while j + 1 < m and merged[j + 1][0] == w2:
                j += 1
            v2 = merged[j][1]  # max value at this weight (sorted by value)
            if v2 > best:
                best = v2
                new_pairs.append((w2, v2))
            i = j + 1
        pairs = new_pairs
        if limit is not None and len(pairs) > limit:
            raise _FrontierTooBig
    return pairs[-1][1]


def prune(items, W):
    """Keep, per weight w, only the W // w highest-value items (safe: at
    most W // w items of weight w can be taken). Items sorted by weight
    ascending, value descending."""
    items.sort(key=lambda t: (t[0], -t[1]))
    out = []
    i = 0
    n = len(items)
    while i < n:
        w = items[i][0]
        cap = W // w
        kept = 0
        while i < n and items[i][0] == w:
            if kept < cap:
                out.append(items[i])
                kept += 1
            i += 1
    return out


def solve_case(items, W):
    usable = [(w, v) for w, v in items if w <= W and v > 0]
    n = len(usable)
    if n == 0:
        return 0
    total_w = 0
    total_v = 0
    for w, v in usable:
        total_w += w
        total_v += v
    if total_w <= W:
        return total_v
    items = prune(usable, W)
    n = len(items)
    total_v = 0
    for _, v in items:
        total_v += v
    cap_cost = n * W
    val_cost = n * total_v
    # Meet in the middle is cheapest only for tiny n (benchmarked: it
    # loses to the frontier already at n = 26).
    if n <= 16:
        mitm_cost = 1 << (n // 2 + 1)
        if mitm_cost <= cap_cost and mitm_cost <= val_cost:
            return mitm(items, W)
    # Tiny capacity: the capacity DP's C-speed map/max loop wins.
    if W <= 64 and cap_cost <= 2000000:
        return cap_dp(items, W)
    # Tiny total value: the value DP wins (e.g. values 1..4).
    if total_v <= 4096 and val_cost <= 2000000:
        return val_dp(items, total_v, W)
    # Otherwise the Pareto frontier is fastest (benchmarked 1.5x-25x
    # faster than capacity DP / meet-in-the-middle on the kit-like tests),
    # except when it grows too big (value tracking weight) — then fall
    # back to meet-in-the-middle for small n, else the cheaper DP.
    try:
        return frontier(items, W)
    except _FrontierTooBig:
        if n <= 34:
            return mitm(items, W)
        if cap_cost <= 2000000:
            return cap_dp(items, W)
        if val_cost <= 2000000:
            return val_dp(items, total_v, W)
        return frontier(items, W, limit=None)


def main(argv):
    # The harness mounts the case at /input and /output in a container,
    # and on every driver it also sets MAKEFUN_INPUT_DIR /
    # MAKEFUN_OUTPUT_DIR to those mounts (under the process driver they
    # are scratch directories, not /input and /output themselves), so
    # read the env vars first. argv overrides exist only for local runs.
    in_dir = argv[1] if len(argv) > 1 else os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = argv[2] if len(argv) > 2 else os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    names = sorted(fn for fn in os.listdir(in_dir) if fn.endswith(".in"))
    in_path = os.path.join(in_dir, names[0])
    with open(in_path, "rb") as f:
        data = f.read()
    nums = list(map(int, data.split()))
    pos = 0
    T = nums[pos]
    pos += 1
    answers = []
    for _ in range(T):
        N = nums[pos]
        W = nums[pos + 1]
        pos += 2
        items = []
        for _ in range(N):
            items.append((nums[pos], nums[pos + 1]))
            pos += 2
        answers.append(str(solve_case(items, W)))
    stem = names[0][:-3]
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, stem + ".out"), "w") as f:
        f.write("\n".join(answers))
        f.write("\n")


if __name__ == "__main__":
    main(sys.argv)
