import math

import pytest

from evalharness.stats import (bootstrap_ci, mcnemar_exact, paired_compare, rate_ci,
                               wilson_interval)


@pytest.mark.parametrize("k,n", [(50, 61), (6, 74), (37, 61), (1, 13)])
def test_wilson_bounds_satisfy_defining_equation(k, n):
    # The Wilson bounds are the proportions p for which the observed rate is
    # exactly z standard errors away: (phat - p)^2 = z^2 p (1 - p) / n.
    # Checking that property is independent of the closed-form formula.
    z, phat = 1.959963984540054, k / n
    for p in wilson_interval(k, n):
        assert (phat - p) ** 2 == pytest.approx(z * z * p * (1 - p) / n, rel=1e-9)
    lo, hi = wilson_interval(k, n)
    assert lo < phat < hi


def test_wilson_zero_events_is_not_degenerate():
    lo, hi = wilson_interval(0, 61)
    assert lo == 0.0
    assert 0.05 < hi < 0.07          # roughly the "rule of three": 3/61 = 4.9%, Wilson ~5.9%
    lo, hi = wilson_interval(61, 61)
    assert hi == 1.0 and 0.93 < lo < 0.95


def test_wilson_empty_is_nan():
    assert all(math.isnan(x) for x in wilson_interval(0, 0))


def test_wilson_and_bootstrap_agree_for_mid_range_rate():
    flags = [True] * 40 + [False] * 21
    w = rate_ci(flags)
    b = bootstrap_ci([float(f) for f in flags], lambda xs: sum(xs) / len(xs))
    assert w[0] == pytest.approx(b[0], abs=0.03)
    assert w[1] == pytest.approx(b[1], abs=0.03)


def test_bootstrap_is_seeded_and_contains_estimate():
    xs = [0.5, 0.7, 0.9, 1.1, 1.3, 2.0, 0.6, 0.8]
    a = bootstrap_ci(xs, lambda v: sorted(v)[len(v) // 2])
    b = bootstrap_ci(xs, lambda v: sorted(v)[len(v) // 2])
    assert a == b
    assert a[0] <= 0.9 <= a[1]


def test_mcnemar_exact():
    assert mcnemar_exact(0, 0) == 1.0
    assert mcnemar_exact(3, 3) == 1.0
    # 0 vs 6 disagreements: 2 * 0.5**6 = 0.03125
    assert mcnemar_exact(0, 6) == pytest.approx(0.03125)
    # 1 vs 6: 2 * (1 + 7) / 128 = 0.125
    assert mcnemar_exact(1, 6) == pytest.approx(0.125)
    assert mcnemar_exact(6, 1) == mcnemar_exact(1, 6)


def test_paired_compare_counts_and_direction():
    a = [True, True, False, False, True, False]
    b = [True, False, True, True, True, True]
    r = paired_compare("accuracy", a, b)
    assert (r.a_only, r.b_only) == (1, 3)
    assert r.diff == pytest.approx(2 / 6)
    assert r.ci[0] <= r.diff <= r.ci[1]
    assert not r.significant
    assert r.to_dict()["p_value"] == pytest.approx(mcnemar_exact(1, 3), abs=1e-4)


def test_paired_compare_identical_runs():
    flags = [True, False, True]
    r = paired_compare("x", flags, flags)
    assert r.diff == 0 and r.ci == (0.0, 0.0) and r.p_value == 1.0


def test_paired_compare_rejects_mismatched_lengths():
    with pytest.raises(ValueError):
        paired_compare("x", [True], [True, False])
