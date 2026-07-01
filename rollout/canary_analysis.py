"""
Phase 3, Step 2: Canary analysis.

At each rollout stage, compare the experimental variant's quality distribution
against baseline using a statistical significance test (Mann-Whitney U --
non-parametric, doesn't assume normality of 1-5 LLM-judge scores).

The rollout only advances when the experimental variant is statistically
NO WORSE than baseline (one-sided test).

This was validated in notebooks/03_canary_statistical_testing.ipynb against
simulated data with known effect sizes before being ported here.
"""
from typing import List, Literal
from scipy import stats as scipy_stats

Verdict = Literal["advance", "hold", "insufficient_data"]

MIN_SAMPLES_PER_GROUP = 30
SIGNIFICANCE_LEVEL = 0.05


def compare_experimental_to_baseline(experimental_scores: List[float], baseline_scores: List[float]) -> dict:
    """
    One-sided Mann-Whitney U test: H1 = experimental scores are stochastically
    LESS than baseline scores. If we can't reject H0 (no evidence experimental
    is worse), we advance the rollout.
    """
    if len(experimental_scores) < MIN_SAMPLES_PER_GROUP or len(baseline_scores) < MIN_SAMPLES_PER_GROUP:
        return {
            "verdict": "insufficient_data",
            "p_value": None,
            "n_experimental": len(experimental_scores),
            "n_baseline": len(baseline_scores),
        }

    # alternative="less" tests whether experimental is stochastically less than baseline
    u_stat, p_value = scipy_stats.mannwhitneyu(
        experimental_scores, baseline_scores, alternative="less"
    )

    is_significantly_worse = p_value < SIGNIFICANCE_LEVEL
    verdict: Verdict = "hold" if is_significantly_worse else "advance"

    return {
        "verdict": verdict,
        "p_value": round(float(p_value), 5),
        "u_statistic": float(u_stat),
        "n_experimental": len(experimental_scores),
        "n_baseline": len(baseline_scores),
        "mean_experimental": round(sum(experimental_scores) / len(experimental_scores), 3),
        "mean_baseline": round(sum(baseline_scores) / len(baseline_scores), 3),
    }
