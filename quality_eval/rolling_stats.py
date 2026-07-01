"""
Phase 2, Step 3: Rolling quality windows.

Tracks quality scores in rolling windows (last N evaluations, last 1h, last 24h)
and computes: mean, standard deviation, P10 (worst 10th percentile), and a
trend classification (improving / stable / degrading).

This logic was first validated in notebooks/02_rolling_quality_windows.ipynb
against synthetic degrading/stable/improving series before being ported here.
"""
import statistics
from datetime import datetime, timedelta
from typing import List, Literal

from sqlalchemy.orm import Session
from sqlalchemy import and_

from flag_service.models import QualityScore

Trend = Literal["improving", "stable", "degrading", "insufficient_data"]


def _percentile(values: List[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    k = (len(ordered) - 1) * (pct / 100)
    f, c = int(k), min(int(k) + 1, len(ordered) - 1)
    if f == c:
        return ordered[f]
    return ordered[f] + (ordered[c] - ordered[f]) * (k - f)


def compute_window_stats(scores: List[float]) -> dict:
    if not scores:
        return {"mean": None, "stddev": None, "p10": None, "n": 0}
    return {
        "mean": round(statistics.mean(scores), 3),
        "stddev": round(statistics.pstdev(scores), 3) if len(scores) > 1 else 0.0,
        "p10": round(_percentile(scores, 10), 3),
        "n": len(scores),
    }


def classify_trend(scores_oldest_to_newest: List[float], slice_size: int = 20) -> Trend:
    """Split the window into an earlier half and a later half; compare means.
    A simple, explainable trend signal -- good enough for dashboard display
    and rollback-adjacent decisions."""
    if len(scores_oldest_to_newest) < slice_size * 2:
        return "insufficient_data"

    earlier = scores_oldest_to_newest[:slice_size]
    later = scores_oldest_to_newest[-slice_size:]
    delta = statistics.mean(later) - statistics.mean(earlier)

    if delta > 0.15:
        return "improving"
    if delta < -0.15:
        return "degrading"
    return "stable"


def get_window(
    db: Session, flag_id: str, variant: str,
    last_n: int = None, since_hours: float = None,
) -> List[QualityScore]:
    query = db.query(QualityScore).filter(
        QualityScore.flag_id == flag_id, QualityScore.variant == variant
    )
    if since_hours is not None:
        cutoff = datetime.utcnow() - timedelta(hours=since_hours)
        query = query.filter(QualityScore.created_at >= cutoff)

    query = query.order_by(QualityScore.created_at.asc())
    rows = query.all()

    if last_n is not None:
        rows = rows[-last_n:]
    return rows


def quality_report(db: Session, flag_id: str) -> dict:
    """Full comparison: experimental vs baseline, across the standard windows."""
    report = {}
    for variant in ("experimental", "baseline"):
        last_100 = get_window(db, flag_id, variant, last_n=100)
        last_1h = get_window(db, flag_id, variant, since_hours=1)
        last_24h = get_window(db, flag_id, variant, since_hours=24)

        scores_100 = [r.score for r in last_100]
        report[variant] = {
            "last_100": compute_window_stats(scores_100),
            "last_1h": compute_window_stats([r.score for r in last_1h]),
            "last_24h": compute_window_stats([r.score for r in last_24h]),
            "trend": classify_trend(scores_100),
        }
    return report
