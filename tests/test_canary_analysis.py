"""Unit tests: canary statistical testing (Phase 3)."""
from rollout.canary_analysis import compare_experimental_to_baseline


def test_insufficient_data():
    result = compare_experimental_to_baseline([3.0] * 5, [3.0] * 5)
    assert result["verdict"] == "insufficient_data"


def test_advance_when_equivalent():
    baseline = [4.0, 4.2, 3.8, 4.1, 3.9] * 8
    experimental = [4.0, 4.1, 3.9, 4.2, 3.8] * 8
    result = compare_experimental_to_baseline(experimental, baseline)
    assert result["verdict"] == "advance"


def test_hold_when_significantly_worse():
    baseline = [4.5] * 40
    experimental = [2.0] * 40
    result = compare_experimental_to_baseline(experimental, baseline)
    assert result["verdict"] == "hold"
    assert result["p_value"] < 0.05
