"""Unit tests: rolling window statistics and trend classification (Phase 2)."""
from quality_eval.rolling_stats import compute_window_stats, classify_trend


def test_compute_window_stats_basic():
    stats = compute_window_stats([1, 2, 3, 4, 5])
    assert stats["mean"] == 3.0
    assert stats["n"] == 5


def test_compute_window_stats_empty():
    stats = compute_window_stats([])
    assert stats["n"] == 0
    assert stats["mean"] is None


def test_classify_trend_degrading():
    scores = [5.0] * 20 + [2.0] * 20
    assert classify_trend(scores) == "degrading"


def test_classify_trend_improving():
    scores = [2.0] * 20 + [5.0] * 20
    assert classify_trend(scores) == "improving"


def test_classify_trend_stable():
    scores = [3.0] * 40
    assert classify_trend(scores) == "stable"


def test_classify_trend_insufficient_data():
    assert classify_trend([3.0, 3.0]) == "insufficient_data"
