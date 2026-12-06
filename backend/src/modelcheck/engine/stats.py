"""Statistics for the scientific view: confidence intervals, correlation,
skill and the paired comparison behind the shared ranks.

Hourly errors are not independent: a model that is 4 kn too strong at
14:00 is likely too strong at 15:00 as well. The plain standard error
would claim far too much certainty, so the sample size is shrunk with the
lag-1 autocorrelation (n_eff = n (1 - rho) / (1 + rho); Wilks, Statistical
Methods in the Atmospheric Sciences). Two models are compared on the
hours both forecast, by the mean difference of their absolute errors with
the same corrected interval (a Diebold-Mariano test at 95 %).
"""

from __future__ import annotations

import math

from modelcheck import config


def mean(values: list[float]) -> float:
    return sum(values) / len(values)


def lag1_autocorrelation(values: list[float]) -> float:
    """Lag-1 autocorrelation of a time-ordered series, clipped to
    [0, AUTOCORR_MAX] (a negative value would claim more certainty)."""
    n = len(values)
    if n < config.MIN_SERIES_VALUES:
        return 0.0
    m = mean(values)
    c0 = sum((x - m) ** 2 for x in values)
    if c0 == 0.0:
        return 0.0
    c1 = sum((values[i] - m) * (values[i + 1] - m) for i in range(n - 1))
    return min(max(c1 / c0, 0.0), config.AUTOCORR_MAX)


def effective_n(values: list[float]) -> float:
    """Sample size corrected for the correlation between neighbouring hours."""
    rho = lag1_autocorrelation(values)
    return max(2.0, len(values) * (1.0 - rho) / (1.0 + rho))


def mean_ci(values: list[float]) -> tuple[float, float | None]:
    """Mean and the half-width of its 95 % confidence interval (None with
    fewer than two values)."""
    m = mean(values)
    n = len(values)
    if n < 2:
        return m, None
    sd = math.sqrt(sum((x - m) ** 2 for x in values) / (n - 1))
    return m, config.CI_Z * sd / math.sqrt(effective_n(values))


def pearson(x: list[float], y: list[float]) -> float | None:
    """Correlation coefficient r, or None when either series is constant."""
    if len(x) < config.MIN_SERIES_VALUES:
        return None
    mx, my = mean(x), mean(y)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y, strict=True))
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    if sxx == 0.0 or syy == 0.0:
        return None
    return sxy / math.sqrt(sxx * syy)


def significantly_better(a: dict[int, float], b: dict[int, float]) -> bool:
    """Model A's absolute errors are significantly smaller than B's on the
    hours both forecast: the 95 % interval of the mean difference lies
    entirely below zero."""
    common = sorted(set(a) & set(b))
    if len(common) < config.MIN_PAIRED_HOURS:
        return False
    diff = [a[h] - b[h] for h in common]
    m, half = mean_ci(diff)
    return half is not None and m + half < 0.0


def shared_ranks(abs_by_model: dict[str, dict[int, float]]) -> dict[str, int]:
    """Rank = 1 + the number of models significantly better. Models with no
    significant difference share a rank, so a ranking never claims more
    than the data supports."""
    return {
        model: 1 + sum(1 for other, errs in abs_by_model.items()
                       if other != model and significantly_better(errs, own))
        for model, own in abs_by_model.items()
    }
