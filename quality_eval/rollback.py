"""
Phase 2, Step 4: Automatic rollback trigger.

When the experimental variant's quality drops below the flag's configured
threshold for a sustained period (default: P10 below threshold for 50+
consecutive evaluations), automatically:
  1. set rollout_percentage to 0
  2. send a Slack alert with the quality data
  3. log the rollback event with full context
Includes a cooldown to prevent flapping (won't re-trigger within N minutes
of the last rollback).
"""
import os
import time
import requests
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from flag_service.models import Flag, FlagStatus, FlagAuditEvent, QualityScore
from .rolling_stats import get_window, compute_window_stats

SLACK_WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL", "")
COOLDOWN_MINUTES = 15


def _send_slack_alert(flag: Flag, stats: dict, reason: str):
    if not SLACK_WEBHOOK_URL:
        return
    message = {
        "text": (
            f":rotating_light: *Auto-rollback triggered* for flag `{flag.name}`\n"
            f"Reason: {reason}\n"
            f"P10 quality: {stats.get('p10')} (threshold: {flag.quality_threshold})\n"
            f"Mean: {stats.get('mean')} | n={stats.get('n')}"
        )
    }
    try:
        requests.post(SLACK_WEBHOOK_URL, json=message, timeout=3)
    except requests.RequestException:
        pass  # never let alerting failures break the rollback itself


def _in_cooldown(db: Session, flag: Flag) -> bool:
    last_rollback = (
        db.query(FlagAuditEvent)
        .filter(FlagAuditEvent.flag_id == flag.id, FlagAuditEvent.action == "rollback")
        .order_by(FlagAuditEvent.created_at.desc())
        .first()
    )
    if not last_rollback:
        return False
    return datetime.utcnow() - last_rollback.created_at < timedelta(minutes=COOLDOWN_MINUTES)


def check_and_maybe_rollback(db: Session, flag: Flag) -> bool:
    """Call this after each new quality score is written (or on a periodic
    scheduler tick). Returns True if a rollback was triggered."""
    trigger = flag.rollback_trigger or {}
    window_size = trigger.get("window", 50)
    min_consecutive = trigger.get("min_consecutive", 50)

    if _in_cooldown(db, flag):
        return False

    recent = get_window(db, str(flag.id), "experimental", last_n=window_size)
    if len(recent) < min_consecutive:
        return False  # not enough data yet to make a rollback decision

    scores = [r.score for r in recent]
    stats = compute_window_stats(scores)

    below_threshold = [s for s in scores if s < flag.quality_threshold]
    sustained_breach = len(below_threshold) >= min_consecutive and stats["p10"] < flag.quality_threshold

    if not sustained_breach:
        return False

    reason = (
        f"P10 quality {stats['p10']} sustained below threshold "
        f"{flag.quality_threshold} for {len(below_threshold)} evaluations"
    )

    flag.rollout_percentage = 0.0
    flag.status = FlagStatus.ROLLED_BACK
    db.add(FlagAuditEvent(
        flag_id=flag.id, action="rollback", actor="auto-rollback-system",
        reason=reason, payload={"stats": stats},
    ))
    db.commit()

    _send_slack_alert(flag, stats, reason)
    return True
