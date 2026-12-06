"""Uncertainty for small test sets.

With 61 answerable cases, one case is worth 1.6 accuracy points, so "82% vs
84%" can easily be noise. This module puts error bars on every headline
number and tests run-vs-run differences properly.

* **Single-run rates** (accuracy, hallucination rate, ...) get a 95% *Wilson
  score interval*. A plain percentile bootstrap is the textbook default, but
  it collapses to [0%, 0%] when no events are observed (0 false refusals out
  of 61 does not prove the true rate is exactly zero), and Wilson behaves well
  at the extremes and at small n. The two agree for mid-range rates; a test
  checks that.
* **Latency percentiles** get a percentile **bootstrap** interval (there is no
  simple closed form for a median's interval).
* **Comparisons between two runs** are *paired*: both runs answer the same
  questions, so we compare case by case rather than treating the runs as
  independent samples. The difference gets a paired bootstrap interval, and
  significance comes from an exact **McNemar test**, which only looks at the
  cases where the runs disagree (A right / B wrong vs A wrong / B right).

Everything is pure Python and seeded, so reports are reproducible.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Callable, Sequence

Z95 = 1.959963984540054
DEFAULT_RESAMPLES = 2000
DEFAULT_SEED = 1234


def wilson_interval(successes: int, n: int, z: float = Z95) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion."""
    if n == 0:
        return (float("nan"), float("nan"))
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def rate_ci(flags: Sequence[bool]) -> tuple[float, float]:
    return wilson_interval(sum(bool(f) for f in flags), len(flags))


def _quantile(sorted_xs: list[float], q: float) -> float:
    pos = (len(sorted_xs) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return sorted_xs[lo] + (sorted_xs[hi] - sorted_xs[lo]) * (pos - lo)


def bootstrap_ci(values: Sequence[float], statistic: Callable[[list[float]], float],
                 n_resamples: int = DEFAULT_RESAMPLES, level: float = 0.95,
                 seed: int = DEFAULT_SEED) -> tuple[float, float]:
    """Percentile bootstrap interval for ``statistic`` over ``values``."""
    values = list(values)
    if not values:
        return (float("nan"), float("nan"))
    rng = random.Random(seed)
    n = len(values)
    stats = sorted(statistic([values[rng.randrange(n)] for _ in range(n)])
                   for _ in range(n_resamples))
    alpha = (1 - level) / 2
    return (_quantile(stats, alpha), _quantile(stats, 1 - alpha))


def mcnemar_exact(a_only: int, b_only: int) -> float:
    """Two-sided exact McNemar p-value.

    ``a_only``: cases only run A gets right; ``b_only``: cases only B gets
    right. Under "no real difference" each disagreement is a fair coin flip.
    """
    n = a_only + b_only
    if n == 0:
        return 1.0
    k = min(a_only, b_only)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


@dataclass
class PairedResult:
    metric: str
    n: int
    rate_a: float
    rate_b: float
    diff: float                    # rate_b - rate_a
    ci: tuple[float, float]        # paired bootstrap 95% CI on diff
    a_only: int                    # flag true in A, false in B
    b_only: int                    # flag true in B, false in A
    p_value: float                 # exact McNemar

    @property
    def significant(self) -> bool:
        return self.p_value < 0.05

    def to_dict(self) -> dict:
        return {"metric": self.metric, "n": self.n, "rate_a": round(self.rate_a, 4),
                "rate_b": round(self.rate_b, 4), "diff": round(self.diff, 4),
                "ci": [round(self.ci[0], 4), round(self.ci[1], 4)],
                "a_only": self.a_only, "b_only": self.b_only,
                "p_value": round(self.p_value, 4)}


def paired_compare(metric: str, a: Sequence[bool], b: Sequence[bool],
                   n_resamples: int = DEFAULT_RESAMPLES, seed: int = DEFAULT_SEED) -> PairedResult:
    """Compare a yes/no metric between two runs on the same cases (same order)."""
    if len(a) != len(b):
        raise ValueError("paired comparison needs the same cases in both runs")
    n = len(a)
    if n == 0:
        nan = float("nan")
        return PairedResult(metric, 0, nan, nan, nan, (nan, nan), 0, 0, 1.0)
    diffs = [int(bool(y)) - int(bool(x)) for x, y in zip(a, b)]
    a_only = sum(1 for d in diffs if d == -1)
    b_only = sum(1 for d in diffs if d == 1)
    ci = bootstrap_ci(diffs, lambda xs: sum(xs) / len(xs), n_resamples=n_resamples, seed=seed)
    return PairedResult(metric, n, sum(map(bool, a)) / n, sum(map(bool, b)) / n,
                        sum(diffs) / n, ci, a_only, b_only, mcnemar_exact(a_only, b_only))


def cohen_kappa(a: Sequence[bool], b: Sequence[bool]) -> float:
    """Cohen's kappa for two raters giving yes/no labels to the same items.

    Raw agreement flatters a judge when one label dominates: if 85% of
    answers are correct, a judge that always says "correct" agrees 85% of
    the time while knowing nothing. Kappa subtracts the agreement expected by
    chance: 1 = perfect, 0 = no better than chance. Rough reading: above 0.8
    strong, 0.6-0.8 substantial, 0.4-0.6 moderate, below 0.4 weak.
    """
    if len(a) != len(b):
        raise ValueError("kappa needs the same items rated by both raters")
    n = len(a)
    if n == 0:
        return float("nan")
    observed = sum(bool(x) == bool(y) for x, y in zip(a, b)) / n
    pa, pb = sum(map(bool, a)) / n, sum(map(bool, b)) / n
    expected = pa * pb + (1 - pa) * (1 - pb)
    if expected == 1.0:  # both raters gave one label to everything
        return 1.0 if observed == 1.0 else 0.0
    return (observed - expected) / (1 - expected)
