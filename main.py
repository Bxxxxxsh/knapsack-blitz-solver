"""Exact 0/1 knapsack solver for make.fun's "0/1 Knapsack Blitz" bounty.

Rebuilt 2026-12-11 in this recorded Muse session so the entry can be
submitted with a full transcript (the 2026-12-10 cloud-subagent draft had
no saved session, and this bounty pays no handed-over places).

Entry contract (from the bounty rules, which override the brief):
  - main.py at the repository root, Python 3.13, standard library only.
  - Reads one batch from /input/<id>.in (the only file in /input) and writes
    one answer line per case to /output/<id>.out. Standard input is closed
    and standard output is not read.
  - Input: T, then per case N and W, then N lines of weight and value.
    1 <= weight <= 10**12, 0 <= value <= 10**9, 0 <= W <= 10**18,
    1 <= T <= 2000, 0 <= N <= 20000, at most 60000 items per test.
  - Every case meets at least one of four bounds (n = usable items):
      (1) n * W <= 2,000,000          -> DP over capacities
      (2) n * total value <= 2,000,000 -> DP over values
      (3) n <= 30                      -> meet in the middle
      (4) total usable weight <= W     -> every usable item fits
  - Answers must be exact optimal integers; the program runs once per test
    under a 1-1.6 s cap on a slow grader, so the per-case method is picked
    by estimated cost and the inner loops use C-accelerated builtins.

Method per case (after dropping unusable items: weight > W, or value 0):
  1. All usable items fit  -> sum of values.
  2. n * W small            -> DP over capacities (map/max, C speed).
  3. n * total value small  -> DP over values (map/min, C speed).
  4. n <= 30                -> meet in the middle.
  5. Otherwise              -> Pareto-frontier DP (exact safety net).

  Note: pairwise "dominance" pruning (drop an item when another weighs no
  more and is worth no less) is NOT valid for 0/1 knapsack: the dominating
  item may itself be in the optimal set, so the dominated item can still be
  needed alongside it (e.g. (1,100) and (2,100) with W=3: optimum 200 uses
  both). A test caught this: pruning halved the practice answers. So no
  item is ever dropped except unusable ones.
"""

import os
import sys
from bisect import bisect_right

# The bounds the bounty guarantees; the DP tables stay within them.
DP_LIMIT = 2000000


def _dp_weight(items, W):
    """Max value with capacity W. Cost is n * W cell updates."""
    dp = [0] * (W + 1)
    for wi, vi in items:
        # dp[w] = max(dp[w], dp[w - wi] + vi) for w >= wi, done with
        # C-level map/max over slices instead of a Python-level loop.
        dp[wi:] = list(map(max, dp[wi:], map(vi.__add__, dp[:W + 1 - wi])))
    return dp[W]


def _dp_value(items, W, total_v):
    """Max value with capacity W, via min weight per value. Cost n * V."""
    INF = 10 ** 30
    dp = [INF] * (total_v + 1)
    dp[0] = 0
    for wi, vi in items:
        dp[vi:] = list(map(min, dp[vi:], map(wi.__add__, dp[:total_v + 1 - vi])))
    for v in range(total_v, -1, -1):
        if dp[v] <= W:
            return v
    return 0


def _pareto_merge(a, b):
    """Merge two weight-sorted, value-strictly-rising state lists, pruning
    dominated states. A state (w, v) is dominated when another state has
    weight <= w and value >= v."""
    out = []
    i = j = 0
    la, lb = len(a), len(b)
    best_v = -1
    while i < la or j < lb:
        if j >= lb or (i < la and a[i][0] <= b[j][0]):
            w, v = a[i]
            i += 1
        else:
            w, v = b[j]
            j += 1
        if v > best_v:
            out.append((w, v))
            best_v = v
    return out


def _pareto_states(items, W):
    """All non-dominated (weight, value) states reachable from items."""
    states = [(0, 0)]
    for wi, vi in items:
        cand = [(w + wi, v + vi) for (w, v) in states if w + wi <= W]
        states = _pareto_merge(states, cand)
    return states


def _meet_in_middle(items, W):
    """Exact solver for n <= 30: split in half, enumerate Pareto-optimal
    subset sums per half, combine with binary search."""
    half = len(items) // 2
    left = _pareto_states(items[:half], W)
    right = _pareto_states(items[half:], W)
    right_w = [w for (w, _v) in right]
    right_v = [v for (_w, v) in right]
    best = 0
    for w, v in left:
        k = bisect_right(right_w, W - w) - 1
        if k >= 0 and v + right_v[k] > best:
            best = v + right_v[k]
    return best


def solve_case(items, W):
    """items: list of (weight, value); W: capacity. Exact optimum."""
    # Drop items that can never be used: too heavy, or worth nothing.
    usable = [(w, v) for (w, v) in items if w <= W and v > 0]
    n = len(usable)
    if n == 0:
        return 0
    total_w = 0
    total_v = 0
    for w, v in usable:
        total_w += w
        total_v += v
    # Bound (4): everything usable fits.
    if total_w <= W:
        return total_v
    # Bound (1): DP over capacities.
    if n * W <= DP_LIMIT:
        return _dp_weight(usable, W)
    # Bound (2): DP over values.
    if n * total_v <= DP_LIMIT:
        return _dp_value(usable, W, total_v)
    # Bound (3): meet in the middle.
    if n <= 30:
        return _meet_in_middle(usable, W)
    # Safety net (the bounty guarantees this is unreachable): exact
    # Pareto-frontier DP, no size bound but exact on any input.
    return _pareto_states(usable, W)[-1][1]


def solve_all(data):
    """data: raw input bytes. Returns the answer text, one line per case."""
    nums = list(map(int, data.split()))
    if not nums:
        return ""
    t = nums[0]
    idx = 1
    out = []
    for _ in range(t):
        n0 = nums[idx]
        W = nums[idx + 1]
        idx += 2
        items = []
        for _ in range(n0):
            items.append((nums[idx], nums[idx + 1]))
            idx += 2
        out.append(str(solve_case(items, W)))
    return "\n".join(out) + "\n"


def main():
    in_path = None
    out_path = None
    try:
        names = os.listdir("/input")
    except OSError:
        names = []
    in_names = sorted(nm for nm in names if nm.endswith(".in"))
    if in_names:
        nm = in_names[0]
        in_path = "/input/" + nm
        out_path = "/output/" + nm[:-3] + ".out"
        os.makedirs("/output", exist_ok=True)
        with open(in_path, "rb") as f:
            data = f.read()
        result = solve_all(data)
        with open(out_path, "w") as f:
            f.write(result)
    else:
        # No /input dir (local testing): stdin in, stdout out.
        result = solve_all(sys.stdin.buffer.read())
        sys.stdout.write(result)


if __name__ == "__main__":
    main()
