"""
Phase 3, Step 1 + 3 wiring: Staged rollout schedules.

A rollout plan is a series of stages, e.g.:
  1% for 2h -> 5% for 6h -> 25% for 24h -> 50% for 24h -> 100%

At each stage boundary the scheduler:
  1. checks whether the stage's duration has elapsed
  2. runs canary_analysis comparing experimental vs baseline
  3. if quality holds up -> advances to the next stage's percentage
  4. if quality is significantly worse -> pauses and alerts (does NOT
     auto-rollback here; that's the separate, stricter trigger in
     quality_eval/rollback.py)

Intended to run as a periodic job (Celery beat / cron), one tick per flag.
"""
import os
import requests
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from flag_service.models import Flag, FlagStatus, RolloutStageRun, FlagAuditEvent
from quality_eval.rolling_stats import get_window
from .canary_analysis import compare_experimental_to_baseline

DEFAULT_SCHEDULE = [
    {"percentage": 1, "duration_hours": 2},
    {"percentage": 5, "duration_hours": 6},
    {"percentage": 25, "duration_hours": 24},
    {"percentage": 50, "duration_hours": 24},
    {"percentage": 100, "duration_hours": 0},
]

SLACK_WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL", "")


def _alert_paused(flag: Flag, canary_result: dict):
    if not SLACK_WEBHOOK_URL:
        return
    msg = {
        "text": (
            f":warning: Rollout for `{flag.name}` paused at {flag.rollout_percentage}%.\n"
            f"Canary verdict: {canary_result['verdict']} (p={canary_result.get('p_value')})"
        )
    }
    try:
        requests.post(SLACK_WEBHOOK_URL, json=msg, timeout=3)
    except requests.RequestException:
        pass


def tick(db: Session, flag: Flag, schedule: list = None):
    """One scheduler tick for a single flag. Call this periodically per active flag."""
    if flag.status not in (FlagStatus.ROLLING_OUT,):
        return  # only staged-rollout-eligible flags advance automatically

    schedule = schedule or DEFAULT_SCHEDULE
    current_run = (
        db.query(RolloutStageRun)
        .filter(RolloutStageRun.flag_id == flag.id, RolloutStageRun.advanced_at.is_(None))
        .order_by(RolloutStageRun.stage_index.desc())
        .first()
    )

    if current_run is None:
        # start the first stage
        stage = schedule[0]
        run = RolloutStageRun(
            flag_id=flag.id, stage_index=0,
            target_percentage=stage["percentage"], duration_hours=stage["duration_hours"],
        )
        db.add(run)
        flag.rollout_percentage = stage["percentage"]
        db.commit()
        return

    elapsed = datetime.utcnow() - current_run.started_at
    if elapsed < timedelta(hours=current_run.duration_hours):
        return  # stage not finished yet

    # Stage duration elapsed -> run canary analysis before advancing
    exp_scores = [r.score for r in get_window(db, str(flag.id), "experimental", last_n=200)]
    base_scores = [r.score for r in get_window(db, str(flag.id), "baseline", last_n=200)]
    result = compare_experimental_to_baseline(exp_scores, base_scores)

    if result["verdict"] == "hold":
        flag.status = FlagStatus.PAUSED
        db.add(FlagAuditEvent(
            flag_id=flag.id, action="pause", actor="rollout-scheduler",
            reason="canary analysis found experimental significantly worse than baseline",
            payload=result,
        ))
        current_run.canary_result = result
        db.commit()
        _alert_paused(flag, result)
        return

    # advance to next stage
    current_run.advanced_at = datetime.utcnow()
    current_run.canary_result = result

    next_index = current_run.stage_index + 1
    if next_index >= len(schedule):
        flag.status = FlagStatus.FULLY_ON
        flag.rollout_percentage = 100
    else:
        next_stage = schedule[next_index]
        flag.rollout_percentage = next_stage["percentage"]
        db.add(RolloutStageRun(
            flag_id=flag.id, stage_index=next_index,
            target_percentage=next_stage["percentage"], duration_hours=next_stage["duration_hours"],
        ))

    db.commit()
