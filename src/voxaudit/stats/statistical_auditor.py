"""Statistical auditing utilities: Wilson CI, Cohen's kappa (judge agreement), and drift z-test."""

from __future__ import annotations

import math


def _normal_z(alpha: float) -> float:
    """Return two-sided critical z-value for common alpha levels (default 0.05 -> 1.959964)."""
    if abs(alpha - 0.05) < 1e-9:
        return 1.959963984540054
    if abs(alpha - 0.01) < 1e-9:
        return 2.5758293035489004
    if abs(alpha - 0.10) < 1e-9:
        return 1.6448536269514722
    # Fallback via scipy if installed, else 95% z
    try:
        from scipy.stats import norm
        return float(norm.ppf(1.0 - alpha / 2.0))
    except ImportError:
        return 1.959963984540054


def wilson_confidence_interval(
    violations: int,
    total_calls: int,
    alpha: float = 0.05,
) -> tuple[float, float, float]:
    """Compute point estimate and exact Wilson score confidence interval for true violation rate."""
    if total_calls <= 0:
        raise ValueError("total_calls must be positive")
    p = violations / total_calls
    z = _normal_z(alpha)
    z2 = z * z
    denom = 1.0 + z2 / total_calls
    center = (p + z2 / (2.0 * total_calls)) / denom
    margin = (z * math.sqrt((p * (1.0 - p) + z2 / (4.0 * total_calls)) / total_calls)) / denom
    low = max(0.0, center - margin)
    high = min(1.0, center + margin)
    return float(p), float(low), float(high)


def cohens_kappa(human_labels: list[bool], judge_labels: list[bool]) -> float:
    """Compute Cohen's kappa measuring agreement between human reviewers and Tier-3 LLM judge."""
    if len(human_labels) != len(judge_labels) or not human_labels:
        raise ValueError("Label lists must be non-empty and of equal length")
    n = len(human_labels)
    tp = sum(1 for h, j in zip(human_labels, judge_labels) if h and j)
    tn = sum(1 for h, j in zip(human_labels, judge_labels) if not h and not j)
    fp = sum(1 for h, j in zip(human_labels, judge_labels) if not h and j)
    fn = sum(1 for h, j in zip(human_labels, judge_labels) if h and not j)

    p_o = (tp + tn) / n
    p_yes = ((tp + fn) / n) * ((tp + fp) / n)
    p_no = ((tn + fp) / n) * ((tn + fn) / n)
    p_e = p_yes + p_no
    if p_e == 1.0:
        return 1.0
    return (p_o - p_e) / (1.0 - p_e)


def violation_rate_drift_test(
    baseline_violations: int,
    baseline_total: int,
    current_violations: int,
    current_total: int,
) -> tuple[float, float]:
    """Two-proportion z-test to detect statistically significant drift in violation rate."""
    p1 = current_violations / current_total
    p2 = baseline_violations / baseline_total
    p_pool = (current_violations + baseline_violations) / (current_total + baseline_total)
    se = math.sqrt(p_pool * (1.0 - p_pool) * (1.0 / current_total + 1.0 / baseline_total))
    if se == 0.0:
        return 0.0, 1.0
    z_stat = (p1 - p2) / se
    p_value = math.erfc(abs(z_stat) / math.sqrt(2.0))
    return float(z_stat), float(p_value)
