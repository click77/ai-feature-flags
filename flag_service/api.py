"""
Phase 1, Step 4: Flag management API.

CRUD for flags, plus:
  POST /flags/{id}/rollout   -> update rollout percentage
  POST /flags/{id}/pause     -> halt rollout at current percentage
  POST /flags/{id}/rollback  -> immediately switch all traffic to baseline
All mutating actions write a FlagAuditEvent with actor + reason.
"""
import uuid
from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from . import models, schemas

Base.metadata.create_all(bind=engine)

app = FastAPI(title="AI Feature Flag Service")


def _log_event(db: Session, flag: models.Flag, action: str, actor: str, reason: str, payload=None):
    event = models.FlagAuditEvent(
        flag_id=flag.id, action=action, actor=actor, reason=reason, payload=payload or {}
    )
    db.add(event)


@app.post("/flags", response_model=schemas.FlagOut)
def create_flag(payload: schemas.FlagCreate, db: Session = Depends(get_db)):
    if db.query(models.Flag).filter_by(name=payload.name).first():
        raise HTTPException(400, f"Flag '{payload.name}' already exists")

    flag = models.Flag(
        name=payload.name,
        description=payload.description,
        baseline_config=payload.baseline_config,
        experimental_config=payload.experimental_config,
        quality_threshold=payload.quality_threshold,
        rollback_trigger=payload.rollback_trigger or {
            "metric": "p10_quality", "window": 50, "min_consecutive": 50
        },
        targeting_rules=payload.targeting_rules or {},
        shadow_mode=payload.shadow_mode,
        status=models.FlagStatus.OFF,
        rollout_percentage=0.0,
    )
    db.add(flag)
    db.flush()
    _log_event(db, flag, "create", "system", "flag created")
    db.commit()
    db.refresh(flag)
    return flag


@app.get("/flags", response_model=list[schemas.FlagOut])
def list_flags(db: Session = Depends(get_db)):
    return db.query(models.Flag).all()


@app.get("/flags/{flag_id}", response_model=schemas.FlagOut)
def get_flag(flag_id: uuid.UUID, db: Session = Depends(get_db)):
    flag = db.query(models.Flag).get(flag_id)
    if not flag:
        raise HTTPException(404, "Flag not found")
    return flag


@app.delete("/flags/{flag_id}", status_code=204)
def delete_flag(flag_id: uuid.UUID, db: Session = Depends(get_db)):
    flag = db.query(models.Flag).get(flag_id)
    if not flag:
        raise HTTPException(404, "Flag not found")
    db.delete(flag)
    db.commit()


@app.post("/flags/{flag_id}/rollout", response_model=schemas.FlagOut)
def update_rollout(flag_id: uuid.UUID, payload: schemas.RolloutUpdate, db: Session = Depends(get_db)):
    flag = db.query(models.Flag).get(flag_id)
    if not flag:
        raise HTTPException(404, "Flag not found")

    flag.rollout_percentage = payload.percentage
    flag.status = (
        models.FlagStatus.FULLY_ON if payload.percentage >= 100
        else models.FlagStatus.ROLLING_OUT if payload.percentage > 0
        else models.FlagStatus.OFF
    )
    _log_event(db, flag, "rollout", payload.actor, payload.reason,
               {"new_percentage": payload.percentage})
    db.commit()
    db.refresh(flag)
    return flag


@app.post("/flags/{flag_id}/pause", response_model=schemas.FlagOut)
def pause_rollout(flag_id: uuid.UUID, payload: schemas.PauseRequest, db: Session = Depends(get_db)):
    flag = db.query(models.Flag).get(flag_id)
    if not flag:
        raise HTTPException(404, "Flag not found")

    flag.status = models.FlagStatus.PAUSED
    _log_event(db, flag, "pause", payload.actor, payload.reason,
               {"percentage_at_pause": flag.rollout_percentage})
    db.commit()
    db.refresh(flag)
    return flag


@app.post("/flags/{flag_id}/rollback", response_model=schemas.FlagOut)
def rollback(flag_id: uuid.UUID, payload: schemas.RollbackRequest, db: Session = Depends(get_db)):
    flag = db.query(models.Flag).get(flag_id)
    if not flag:
        raise HTTPException(404, "Flag not found")

    flag.rollout_percentage = 0.0
    flag.status = models.FlagStatus.ROLLED_BACK
    _log_event(db, flag, "rollback", payload.actor, payload.reason,
               {"triggered_by": payload.actor})
    db.commit()
    db.refresh(flag)
    return flag


@app.get("/flags/{flag_id}/evaluate")
def evaluate(flag_id: uuid.UUID, user_id: str, segment: str = "", geo: str = "", db: Session = Depends(get_db)):
    """Server-side evaluation endpoint (mirrors the SDK's local logic, used when
    the SDK's cache is cold or for debugging)."""
    from .targeting import evaluate_variant

    flag = db.query(models.Flag).get(flag_id)
    if not flag:
        raise HTTPException(404, "Flag not found")

    variant = evaluate_variant(
        user_context={"user_id": user_id, "segment": segment, "geo": geo},
        flag_name=flag.name,
        rollout_percentage=flag.rollout_percentage,
        targeting_rules=flag.targeting_rules,
    )
    config = flag.experimental_config if variant == "experimental" else flag.baseline_config
    return {"variant": variant, "config": config, "shadow_mode": flag.shadow_mode}


@app.get("/flags/{flag_id}/quality_report")
def quality_report_endpoint(flag_id: uuid.UUID, db: Session = Depends(get_db)):
    """Backs the dashboard's quality comparison view (Phase 4, Step 2)."""
    from quality_eval.rolling_stats import quality_report

    flag = db.query(models.Flag).get(flag_id)
    if not flag:
        raise HTTPException(404, "Flag not found")
    return quality_report(db, str(flag.id))
