"""Logs de salto e índices. Los resultados no se persisten."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from . import access, auth, models, schemas
from .db import get_db
from .jump_calculators import (
    build_jump_timeline,
    coordination_index,
    dynamic_reactivity_index,
    elastic_index,
    reactive_strength_index,
    team_cmj_reference,
)
from .jump_reference import get_group, reference_catalog, score_cmj

router = APIRouter(tags=["jumps"])

JUMP_TYPES = {"SJ", "CMJ", "ABK", "DJ"}


def _athlete_or_404(db: Session, user: models.User, athlete_id: int) -> models.Athlete:
    athlete = db.query(models.Athlete).filter(models.Athlete.id == athlete_id).first()
    access.assert_can_access_athlete(user, athlete)
    return athlete


def _latest_by_type(logs: list[models.JumpLog]) -> dict[str, models.JumpLog]:
    latest: dict[str, models.JumpLog] = {}
    for log in sorted(logs, key=lambda item: (item.date, item.id)):
        latest[log.jump_type] = log
    return latest


def _height(log: Optional[models.JumpLog]) -> Optional[float]:
    return None if log is None else log.height_cm


def jump_to_dict(log: models.JumpLog) -> dict:
    return {
        "id": log.id,
        "athlete_id": log.athlete_id,
        "date": log.date,
        "jump_type": log.jump_type,
        "height_cm": log.height_cm,
        "box_height_cm": log.box_height_cm,
        "contact_time_ms": log.contact_time_ms,
        "created_at": log.created_at,
    }


@router.post("/athletes/{athlete_id}/jumps", response_model=schemas.JumpLogResponse)
def create_jump_log(
    athlete_id: int,
    payload: schemas.JumpLogCreate,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> dict:
    _athlete_or_404(db, user, athlete_id)
    log = models.JumpLog(
        athlete_id=athlete_id,
        date=payload.date,
        jump_type=payload.jump_type,
        height_cm=payload.height_cm,
        box_height_cm=payload.box_height_cm,
        contact_time_ms=payload.contact_time_ms,
        created_at=datetime.now(timezone.utc),
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return jump_to_dict(log)


@router.get("/athletes/{athlete_id}/jumps", response_model=list[schemas.JumpLogResponse])
def list_jump_logs(
    athlete_id: int,
    jump_type: Optional[str] = Query(default=None),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> list[dict]:
    _athlete_or_404(db, user, athlete_id)
    normalized_type = None
    if jump_type is not None:
        normalized_type = jump_type.strip().upper()
        if normalized_type not in JUMP_TYPES:
            raise HTTPException(status_code=400, detail="jump_type debe ser SJ, CMJ, ABK o DJ")
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(status_code=400, detail="date_from no puede ser posterior a date_to")

    query = db.query(models.JumpLog).filter(models.JumpLog.athlete_id == athlete_id)
    if normalized_type is not None:
        query = query.filter(models.JumpLog.jump_type == normalized_type)
    if date_from is not None:
        query = query.filter(models.JumpLog.date >= date_from)
    if date_to is not None:
        query = query.filter(models.JumpLog.date <= date_to)
    logs = query.order_by(models.JumpLog.date.desc(), models.JumpLog.id.desc()).all()
    return [jump_to_dict(log) for log in logs]


@router.delete("/jumps/{jump_id}")
def delete_jump_log(
    jump_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> dict[str, str]:
    log = db.query(models.JumpLog).filter(models.JumpLog.id == jump_id).first()
    if log is None:
        raise HTTPException(status_code=404, detail="Jump log not found")
    athlete = db.query(models.Athlete).filter(models.Athlete.id == log.athlete_id).first()
    access.assert_can_access_athlete(user, athlete)
    db.delete(log)
    db.commit()
    return {"detail": "Jump log deleted"}


@router.get("/athletes/{athlete_id}/jumps/timeline")
def jump_timeline(
    athlete_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> list[dict]:
    _athlete_or_404(db, user, athlete_id)
    logs = (
        db.query(models.JumpLog)
        .filter(models.JumpLog.athlete_id == athlete_id)
        .order_by(models.JumpLog.date.asc(), models.JumpLog.id.asc())
        .all()
    )
    return build_jump_timeline(
        [
            {
                "id": log.id,
                "date": log.date,
                "jump_type": log.jump_type,
                "height_cm": log.height_cm,
                "box_height_cm": log.box_height_cm,
                "contact_time_ms": log.contact_time_ms,
            }
            for log in logs
        ]
    )


@router.get("/athletes/{athlete_id}/jumps/indices")
def jump_indices(
    athlete_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> dict:
    _athlete_or_404(db, user, athlete_id)
    logs = db.query(models.JumpLog).filter(models.JumpLog.athlete_id == athlete_id).all()
    latest = _latest_by_type(logs)
    sj = latest.get("SJ")
    cmj = latest.get("CMJ")
    abk = latest.get("ABK")
    dj = latest.get("DJ")
    if dj is None:
        rsi = reactive_strength_index(None, None)
        rsi["missing"] = ["DJ"]
        dri = dynamic_reactivity_index(None, None, None)
        dri["missing"] = ["DJ"]
    else:
        rsi = reactive_strength_index(dj.height_cm, dj.contact_time_ms)
        dri = dynamic_reactivity_index(dj.height_cm, dj.box_height_cm, dj.contact_time_ms)
    return {
        "sj": None if sj is None else jump_to_dict(sj),
        "cmj": None if cmj is None else jump_to_dict(cmj),
        "abk": None if abk is None else jump_to_dict(abk),
        "dj": None if dj is None else jump_to_dict(dj),
        "ie": elastic_index(_height(sj), _height(cmj)),
        "ic": coordination_index(_height(cmj), _height(abk)),
        "rsi": rsi,
        "dri": dri,
    }


def _last_cmj(db: Session, athlete_id: int) -> Optional[models.JumpLog]:
    return (
        db.query(models.JumpLog)
        .filter(models.JumpLog.athlete_id == athlete_id, models.JumpLog.jump_type == "CMJ")
        .order_by(models.JumpLog.date.desc(), models.JumpLog.id.desc())
        .first()
    )


def _team_cmj_heights(db: Session, athlete: models.Athlete) -> list[float]:
    peers = (
        db.query(models.Athlete)
        .filter(
            models.Athlete.team_id == athlete.team_id,
            models.Athlete.coach_id == athlete.coach_id,
        )
        .all()
    )
    heights: list[float] = []
    for peer in peers:
        log = _last_cmj(db, peer.id)
        if log is not None:
            heights.append(log.height_cm)
    return heights


@router.get("/athletes/{athlete_id}/jumps/zscore")
def jump_zscore(
    athlete_id: int,
    group_id: Optional[str] = Query(default=None),
    compare: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> dict:
    athlete = _athlete_or_404(db, user, athlete_id)
    compare_team = (compare or "").strip().lower() == "team"
    if compare is not None and not compare_team:
        raise HTTPException(status_code=400, detail="compare debe ser team")

    cmj = _last_cmj(db, athlete_id)

    if compare_team:
        if athlete.team_id is None:
            return {"available": False, "reason": "El atleta no tiene equipo"}
        if cmj is None:
            return {"available": False, "reason": "El atleta no tiene CMJ"}
        distribution = team_cmj_reference(_team_cmj_heights(db, athlete))
        if not distribution["available"]:
            return {"available": False, "reason": distribution["reason"]}
        scored = score_cmj(cmj.height_cm, distribution["media"], distribution["sd"])
        if scored is None:
            return {"available": False, "reason": "El desvío poblacional del equipo es 0"}
        return {"available": True, "n": distribution["n"], **scored}

    if not group_id:
        raise HTTPException(status_code=400, detail="Indicá group_id o compare=team")
    group = get_group(group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="Grupo de referencia no encontrado")
    if cmj is None:
        raise HTTPException(status_code=404, detail="No hay un CMJ registrado para este atleta")
    scored = score_cmj(cmj.height_cm, group["media"], group["sd"])
    if scored is None:
        raise HTTPException(status_code=400, detail="El grupo de referencia tiene SD 0")
    return {"group_id": group["id"], "group_name": group["name"], "sex": group["sex"], **scored}


@router.get("/jump-reference")
def jump_reference(
    sex: Optional[str] = Query(default=None),
    user: models.User = Depends(auth.require_full_session),
) -> list[dict]:
    if sex is not None:
        normalized = sex.strip().upper()
        if normalized not in {"F", "M"}:
            raise HTTPException(status_code=400, detail='sex debe ser "F" o "M"')
        sex = normalized
    return reference_catalog(sex)
