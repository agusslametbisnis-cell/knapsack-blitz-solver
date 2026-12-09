# 0/1 Knapsack Blitz — Strategy

## The task

Exact 0/1 knapsack, Python 3.13, stdlib only. One run reads a batch of
cases from `MAKEFUN_INPUT_DIR` (`/input/<id>.in` in the grader) and writes
one answer per case to `MAKEFUN_OUTPUT_DIR` (`/output/<id>.out`). Every
case meets at least one of four bounds: n×W ≤ 2,000,000, n×total value ≤
2,000,000, n ≤ 30, or every usable item fits. Scoring: pass every hidden
test, then least CPU time wins.

## Method selection (per case, benchmarked on kit-shaped tests)

1. **Filter + safe reduction.** Drop items heavier than W and value-0
   items. If every usable item fits, the answer is the sum of values.
   Then the per-weight cap: at most ⌊W/w⌋ items of weight w can ever be
   taken, so only the highest-value ones of each weight are kept. (Naive
   dominance pruning — dropping an item dominated by a lighter one — is
   UNSAFE here: a solution can take both, so it was not used.)
2. **Meet in the middle** only for n ≤ 16 (enumeration is trivially
   small there; it loses to the frontier already at n = 26).
3. **Capacity DP** (map/max vectorized inner loop) only for W ≤ 64.
4. **Value DP** (map/min) only when total value ≤ 4,096
   (e.g. values 1..4).
5. **Pareto-frontier DP** otherwise — the workhorse. It keeps, per
   weight, the max value, with strictly increasing values. The
   one-pair-per-weight rule is essential: without it, subsets sharing a
   weight with different values all survive and the list explodes
   (found by a 20 s hang + OOM in testing). If the frontier ever grows
   past 5,000 pairs (value tracking weight closely, e.g. value ≈
   weight/1,000), it aborts and falls back to meet-in-the-middle
   (n ≤ 34) or the cheaper DP. Legit cases peak at ~1,700 pairs.

## Measured times (this machine, Python 3.13, best of 3, incl. startup)

- Public examples: ex1/ex2/ex3 ≈ 21 ms each, p1-practice (20 cases)
  149 ms. `grade-local --driver process`: **100/100, 4/4 passed**,
  L1 regrade reproduced byte for byte.
- Synthetic hidden-like tests: 1,500 small cases 8 ms; 3× all-fit
  15,000-item cases 9 ms; N=20,000 W=4,000 14 ms; 40 mixed cases
  8 ms; MITM n=26/28/30 4 ms; N=150 W=8,000 95 ms; N=20,000 W=60
  22 ms; 20 cases n=80–120 72 ms; N=500 values 1–4 199 ms.

## Verification

- All 4 public examples pass via `grade-local --driver process`.
- All methods cross-checked against brute force on 60 random small
  cases, and against each other on every synthetic test.
