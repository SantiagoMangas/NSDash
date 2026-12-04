import json
import math
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from . import access, asr_calculator, auth, models, schemas, rsa_calculator, speed_calculator, team_grouping, vam_calculator
from .catalog_seed import seed_sports_catalog
from .panel_helpers import (
    athlete_query_with_relations,
    get_owned_team,
    migrate_legacy_sport_to_sport_id,
    serialize_athlete,
    sync_legacy_sport_string,
    validate_athlete_relations,
)
from .session_calculators import hiit_continuo, hiit_corto, hiit_largo, mas_training, rsa, tempo_run
from . import training_session_persist
from .db import Base, SessionLocal, engine, get_db, get_db_backend_name, log_db_startup_info
from .sqlite_startup_backup import try_backup_sqlite_before_migrations
from .demo_seed import seed_showcase_data
from .user_routes import router as user_router
from .jump_routes import router as jump_router
from .strength_percentage import (
    apply_exercise_percentage_curves,
    build_percentage_table,
    migrate_exercise_percentage_curve_column,
)
from .strength_log_kinds import (
    LOG_KIND_PULL_UP,
    LOG_KIND_RM_ESTIMATED,
    PULL_UP_MODALITIES,
    resolve_log_kind_for_exercise_name,
)
from .strength_rm import (
    apply_exercise_rm_profiles,
    compute_estimated_rm,
    get_exercise_for_log,
    migrate_exercise_rm_columns,
    recalculate_all_training_logs_rm,
)

DEFAULT_ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:3001",
    "https://ns-dash.vercel.app",
]


def get_allowed_origins() -> list[str]:
    raw = os.getenv("ALLOWED_ORIGINS", "")
    extra = [origin.strip() for origin in raw.split(",") if origin.strip()]
    # Merge defaults with env so local dev keeps working in production too.
    return list(dict.fromkeys(DEFAULT_ALLOWED_ORIGINS + extra))


app = FastAPI()
app.include_router(user_router)
app.include_router(jump_router)

UPLOADS_DIR = Path(__file__).resolve().parent / "uploads" / "athlete-photos"
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
# Límite razonable para fotos de celular sin saturar disco en el servidor.
ATHLETE_PHOTO_MAX_BYTES = 8 * 1024 * 1024
ATHLETE_PHOTO_TYPES = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/pjpeg": ".jpg",
    "image/png": ".png",
    "image/x-png": ".png",
    "image/webp": ".webp",
}


def _athlete_photo_extension(content_type: str, data: bytes) -> str | None:
    ct = (content_type or "").split(";")[0].strip().lower()
    ext = ATHLETE_PHOTO_TYPES.get(ct)
    if ext is not None:
        return ext
    if len(data) >= 3 and data[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if len(data) >= 8 and data[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None

app.mount("/uploads", StaticFiles(directory=UPLOADS_DIR.parent), name="uploads")

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_allowed_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Catálogo fuerza — hoja "RM para app", columna O, filas 35–58.
# Fuente: Estimación 1RM - E-pley (4).xlsx (24 ejercicios).
# Typos alineados al Excel (confirmar con Nico antes de corregir en DB):
#   - "Prufundo" (Snatch colgado), "Domianda" (dominada prona), "Traccion" sin tilde en vertical.
# Excepción: "Oly - Clean & Jerk - Envión" en app SIN espacio final; el Excel a veces trae espacio al final (audit hace .strip()).
STRENGTH_EXERCISES = [
    "Sentadilla - Front Squat",
    "Sentadilla - Box Squat",
    "Sentadilla - Back Squat",
    "Push Press - Br",
    "Press Plano - Br",
    "Press Militar - Estricto",
    "Peso muerto - Sumo",
    "Peso muerto - Rumano",
    "Peso muerto - Convencional",
    "Hips Thrust - Br",
    "Tracción Horizontal - Remo a 90°",
    "Traccion Vertical - Dominadas Agarre Neutro",
    "Traccion Vertical - Dominada Palmar",
    "Traccion Vertical - Domianda Prona",
    "Traccion Vertical - Dominada Prona Abierta",
    "Oly - Split Jerk - 2do tiempo de tijera",
    "Oly - Snatch - Arranque",
    "Oly - Power Jerk - 2do tiempo de potencia",
    "Oly - Clean & Jerk - Envión",
    "Oly - Clean - Cargada",
    "DLO - Hang Sq Snatch - Arranque de Colgado a Prufundo",
    "DLO - Hang Sq Clean - Cargada de Colgado a Profundo",
    "DLO - Hang Power Snatch - Arranque de Colgado",
    "DLO - Hang Power Clean - Cargada de Colgado",
]

# Renombra ejercicios legacy / catálogo anterior → Excel (conserva exercise_id y logs).
STRENGTH_EXERCISE_RENAMES: dict[str, str] = {
    "Back Squat": "Sentadilla - Back Squat",
    "Deadlift": "Peso muerto - Convencional",
    "Bench Press": "Press Plano - Br",
    "Overhead Press": "Press Militar - Estricto",
    "Hip Thrust": "Hips Thrust - Br",
    "Sentadilla frontal": "Sentadilla - Front Squat",
    "Sentadilla Back": "Sentadilla - Back Squat",
    "Sentadilla al Cajon": "Sentadilla - Box Squat",
    "Peso muerto": "Peso muerto - Convencional",
    "Peso muerto rumano": "Peso muerto - Rumano",
    "Press Militar - Br": "Press Militar - Estricto",
    "Hips Thrust": "Hips Thrust - Br",
    "Thruster - Br": "Sentadilla - Front Squat",
    "Oly - Clean": "Oly - Clean - Cargada",
    "Oly - Clean and Jerk": "Oly - Clean & Jerk - Envión",
    "Oly - Split Jerk": "Oly - Split Jerk - 2do tiempo de tijera",
    "Oly - Snatch": "Oly - Snatch - Arranque",
    "Oly - Power Jerk": "Oly - Power Jerk - 2do tiempo de potencia",
    "DLO - Hang Sq Clean": "DLO - Hang Sq Clean - Cargada de Colgado a Profundo",
    "DLO - Hang Sq Snatch": "DLO - Hang Sq Snatch - Arranque de Colgado a Prufundo",
    "DLO - Hang Power Clean": "DLO - Hang Power Clean - Cargada de Colgado",
    "DLO - Hang Power Snatch": "DLO - Hang Power Snatch - Arranque de Colgado",
}
ATHLETE_PROFILE_COLUMNS: dict[str, str] = {
    "sport": "VARCHAR(100)",
    "height_cm": "FLOAT",
    "body_weight_kg": "FLOAT",
    "goal": "VARCHAR(500)",
    "notes": "TEXT",
    "preferred_speed_test_id": "INTEGER",
    "sex": "VARCHAR(1)",
}

ATHLETE_PANEL_COLUMNS: dict[str, str] = {
    "team_id": "INTEGER",
    "sport_id": "INTEGER",
    "position_id": "INTEGER",
    "birth_date": "DATE",
    "injuries": "TEXT",
    "email": "VARCHAR(255)",
    "phone": "VARCHAR(50)",
    "photo_url": "VARCHAR(2048)",
}

SPEED_TEST_COLUMNS: dict[str, str] = {
    "velocidad_pico_kmh": "FLOAT",
}

USER_PROFILE_COLUMNS: dict[str, str] = {
    "role": "VARCHAR(20) NOT NULL DEFAULT 'coach'",
    "name": "VARCHAR(255)",
    "photo_url": "VARCHAR(2048)",
    "bio": "TEXT",
    "phone": "VARCHAR(50)",
    "is_active": "BOOLEAN NOT NULL DEFAULT 1",
    "must_change_password": "BOOLEAN NOT NULL DEFAULT 0",
    "auth_token_version": "INTEGER NOT NULL DEFAULT 0",
}


def migrate_user_profile_columns() -> None:
    existing_columns = {column["name"] for column in inspect(engine).get_columns("users")}
    with engine.begin() as connection:
        for column_name, column_type in USER_PROFILE_COLUMNS.items():
            if column_name not in existing_columns:
                connection.execute(
                    text(f"ALTER TABLE users ADD COLUMN {column_name} {column_type}")
                )


def sync_user_roles_and_admin_profile(db: Session) -> None:
    """Migra is_admin → role y perfila al admin de plataforma."""
    users = db.query(models.User).all()
    changed = False
    for user in users:
        email = (user.email or "").strip().lower()
        if user.is_admin or email == access.PLATFORM_ADMIN_EMAIL.lower():
            if user.role != access.ROLE_ADMIN:
                user.role = access.ROLE_ADMIN
                changed = True
            if not user.is_admin:
                user.is_admin = True
                changed = True
            if not user.name:
                user.name = "Nicolás Sesma"
                changed = True
        elif not getattr(user, "role", None) or user.role not in (
            access.ROLE_ADMIN,
            access.ROLE_COACH,
        ):
            user.role = access.ROLE_COACH
            changed = True
        if user.is_active is None:
            user.is_active = True
            changed = True
    if changed:
        db.commit()


def get_admin_initial_password() -> str:
    password = os.getenv("ADMIN_INITIAL_PASSWORD", "").strip()
    if len(password) < auth.MIN_PASSWORD_LENGTH:
        raise RuntimeError(
            "Definí ADMIN_INITIAL_PASSWORD (mín. 8 caracteres) antes del primer arranque con DB vacía."
        )
    return password

def migrate_athlete_profile_columns() -> None:
    existing_columns = {
        column["name"] for column in inspect(engine).get_columns("athletes")
    }
    with engine.begin() as connection:
        for column_name, column_type in ATHLETE_PROFILE_COLUMNS.items():
            if column_name not in existing_columns:
                connection.execute(
                    text(f"ALTER TABLE athletes ADD COLUMN {column_name} {column_type}")
                )


def migrate_athlete_panel_columns() -> None:
    existing_columns = {
        column["name"] for column in inspect(engine).get_columns("athletes")
    }
    with engine.begin() as connection:
        for column_name, column_type in ATHLETE_PANEL_COLUMNS.items():
            if column_name not in existing_columns:
                connection.execute(
                    text(f"ALTER TABLE athletes ADD COLUMN {column_name} {column_type}")
                )


def migrate_exercise_log_kind_column() -> None:
    existing_columns = {column["name"] for column in inspect(engine).get_columns("exercises")}
    with engine.begin() as connection:
        if "log_kind" not in existing_columns:
            connection.execute(
                text(
                    f"ALTER TABLE exercises ADD COLUMN log_kind VARCHAR(32) "
                    f"DEFAULT '{LOG_KIND_RM_ESTIMATED}'"
                )
            )


def migrate_training_log_pull_up_modality_column() -> None:
    existing_columns = {column["name"] for column in inspect(engine).get_columns("training_logs")}
    with engine.begin() as connection:
        if "pull_up_modality" not in existing_columns:
            connection.execute(
                text("ALTER TABLE training_logs ADD COLUMN pull_up_modality VARCHAR(20)")
            )


def apply_exercise_log_kinds(db: Session) -> None:
    for exercise in db.query(models.Exercise).all():
        exercise.log_kind = resolve_log_kind_for_exercise_name(exercise.name)
    db.commit()


def migrate_speed_test_columns() -> None:
    existing_columns = {
        column["name"] for column in inspect(engine).get_columns("speed_tests")
    }
    with engine.begin() as connection:
        for column_name, column_type in SPEED_TEST_COLUMNS.items():
            if column_name not in existing_columns:
                connection.execute(
                    text(f"ALTER TABLE speed_tests ADD COLUMN {column_name} {column_type}")
                )


def migrate_exercise_log_kind_column() -> None:
    existing_columns = {column["name"] for column in inspect(engine).get_columns("exercises")}
    with engine.begin() as connection:
        if "log_kind" not in existing_columns:
            connection.execute(
                text(
                    f"ALTER TABLE exercises ADD COLUMN log_kind VARCHAR(32) "
                    f"DEFAULT '{LOG_KIND_RM_ESTIMATED}'"
                )
            )


def migrate_training_log_pull_up_modality_column() -> None:
    existing_columns = {column["name"] for column in inspect(engine).get_columns("training_logs")}
    with engine.begin() as connection:
        if "pull_up_modality" not in existing_columns:
            connection.execute(
                text("ALTER TABLE training_logs ADD COLUMN pull_up_modality VARCHAR(20)")
            )


def migrate_training_session_saved_at() -> None:
    """Marca cuándo se guardó cada sesión (orden real del historial)."""
    for table in ("tempo_run_sessions", "saved_training_sessions"):
        existing_columns = {column["name"] for column in inspect(engine).get_columns(table)}
        with engine.begin() as connection:
            if "saved_at" not in existing_columns:
                connection.execute(text(f"ALTER TABLE {table} ADD COLUMN saved_at DATETIME"))
            connection.execute(
                text(
                    f"UPDATE {table} SET saved_at = datetime(date, '+' || id || ' seconds') "
                    "WHERE saved_at IS NULL"
                )
            )


def apply_exercise_log_kinds(db: Session) -> None:
    for exercise in db.query(models.Exercise).all():
        exercise.log_kind = resolve_log_kind_for_exercise_name(exercise.name)
    db.commit()


def migrate_strength_exercises(db: Session) -> None:
    changed = False
    for old_name, new_name in STRENGTH_EXERCISE_RENAMES.items():
        exercise = (
            db.query(models.Exercise).filter(models.Exercise.name == old_name).first()
        )
        if exercise is None:
            continue
        target = (
            db.query(models.Exercise).filter(models.Exercise.name == new_name).first()
        )
        if target is not None and target.id != exercise.id:
            db.query(models.TrainingLog).filter(
                models.TrainingLog.exercise_id == exercise.id
            ).update(
                {models.TrainingLog.exercise_id: target.id},
                synchronize_session=False,
            )
            db.delete(exercise)
            changed = True
            continue
        if target is not None:
            continue
        exercise.name = new_name
        changed = True

    existing_names = {exercise.name for exercise in db.query(models.Exercise).all()}
    missing_names = [name for name in STRENGTH_EXERCISES if name not in existing_names]
    if missing_names:
        has_legacy_type = "type" in {
            column["name"] for column in inspect(engine).get_columns("exercises")
        }
        for name in missing_names:
            if has_legacy_type:
                db.execute(
                    text("INSERT INTO exercises (name, type) VALUES (:name, :exercise_type)"),
                    {"name": name, "exercise_type": "strength"},
                )
            else:
                db.add(models.Exercise(name=name))
        changed = True

    if changed:
        db.commit()


DEFAULT_ADMIN_EMAIL = access.PLATFORM_ADMIN_EMAIL


@app.on_event("startup")
def on_startup() -> None:
    auth.assert_production_secret_key()
    log_db_startup_info()
    try_backup_sqlite_before_migrations()
    Base.metadata.create_all(bind=engine)
    migrate_athlete_profile_columns()
    migrate_athlete_panel_columns()
    migrate_speed_test_columns()
    migrate_user_profile_columns()
    migrate_exercise_rm_columns()
    migrate_exercise_percentage_curve_column()
    migrate_exercise_log_kind_column()
    migrate_training_log_pull_up_modality_column()
    migrate_training_session_saved_at()
    with SessionLocal() as db:
        if db.query(models.User).count() == 0:
            initial_password = get_admin_initial_password()
            db.add(
                models.User(
                    email=DEFAULT_ADMIN_EMAIL,
                    password_hash=auth.hash_password(initial_password),
                    is_admin=True,
                    role=access.ROLE_ADMIN,
                    name="Nicolás Sesma",
                    is_active=True,
                    must_change_password=False,
                )
            )
            db.commit()
        sync_user_roles_and_admin_profile(db)
        migrate_strength_exercises(db)
        apply_exercise_log_kinds(db)
        apply_exercise_rm_profiles(db)
        apply_exercise_percentage_curves(db)
        recalculate_all_training_logs_rm(db)
        seed_sports_catalog(db)
        seed_showcase_data(db)
        migrate_legacy_sport_to_sport_id(db)


@app.get("/")
def read_root() -> dict[str, str]:
    return {"message": "Backend is running"}


@app.get("/health")
def health_check() -> dict[str, str]:
    """Simple health check endpoint to verify CORS is working."""
    return {"status": "ok", "database": get_db_backend_name()}


@app.get("/test-auth")
def test_auth(user: models.User = Depends(auth.get_current_user)) -> dict[str, int]:
    """Test endpoint to verify auth and CORS work together."""
    return {"user_id": user.id}


@app.post("/auth/login", response_model=schemas.LoginResponse)
def login(login_request: schemas.LoginRequest, db: Session = Depends(get_db)) -> dict[str, object]:
    email = login_request.email.strip().lower()
    user = db.query(models.User).filter(models.User.email == email).first()

    if not user or not auth.verify_password(login_request.password, user.password_hash):
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=401,
            detail="Cuenta desactivada",
        )

    access_token = auth.create_access_token_for_user(user)
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "must_change_password": user.must_change_password,
        "role": user.role,
    }


@app.post("/auth/register", response_model=schemas.UserResponse)
def register(
    _register_request: schemas.LoginRequest,
    _db: Session = Depends(get_db),
) -> models.User:
    raise HTTPException(status_code=403, detail="El registro público está deshabilitado.")


@app.post("/teams", response_model=schemas.TeamResponse)
def create_team(
    team: schemas.TeamCreate,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> models.Team:
    db_team = models.Team(
        coach_id=user.id,
        name=team.name,
        image_url=team.image_url,
    )
    db.add(db_team)
    db.commit()
    db.refresh(db_team)
    return db_team


@app.get("/teams", response_model=list[schemas.TeamResponse])
def list_teams(
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> list[models.Team]:
    return access.teams_query(db, user).all()


@app.patch("/teams/{team_id}", response_model=schemas.TeamResponse)
def update_team(
    team_id: int,
    team_update: schemas.TeamUpdate,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> models.Team:
    db_team = access.get_team_for_user(db, team_id, user)
    update_data = team_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(db_team, field, value)
    db.commit()
    db.refresh(db_team)
    return db_team


@app.delete("/teams/{team_id}")
def delete_team(
    team_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> dict[str, str]:
    db_team = access.get_team_for_user(db, team_id, user)
    db.query(models.Athlete).filter(models.Athlete.team_id == team_id).update(
        {models.Athlete.team_id: None},
        synchronize_session=False,
    )
    db.delete(db_team)
    db.commit()
    return {"detail": "Team deleted"}


@app.get("/sports", response_model=list[schemas.SportResponse])
def list_sports(
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> list[models.Sport]:
    return db.query(models.Sport).order_by(models.Sport.name.asc()).all()


@app.post("/sports", response_model=schemas.SportResponse)
def create_sport(
    sport: schemas.SportCreate,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> models.Sport:
    existing = db.query(models.Sport).filter(models.Sport.name == sport.name).first()
    if existing is not None:
        raise HTTPException(status_code=409, detail="Sport already exists")
    db_sport = models.Sport(name=sport.name)
    db.add(db_sport)
    db.commit()
    db.refresh(db_sport)
    return db_sport


@app.patch("/sports/{sport_id}", response_model=schemas.SportResponse)
def update_sport(
    sport_id: int,
    sport_update: schemas.SportUpdate,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> models.Sport:
    db_sport = db.query(models.Sport).filter(models.Sport.id == sport_id).first()
    if db_sport is None:
        raise HTTPException(status_code=404, detail="Sport not found")
    update_data = sport_update.model_dump(exclude_unset=True)
    if "name" in update_data and update_data["name"] != db_sport.name:
        conflict = (
            db.query(models.Sport)
            .filter(models.Sport.name == update_data["name"], models.Sport.id != sport_id)
            .first()
        )
        if conflict is not None:
            raise HTTPException(status_code=409, detail="Sport already exists")
    for field, value in update_data.items():
        setattr(db_sport, field, value)
    db.commit()
    db.refresh(db_sport)
    return db_sport


@app.delete("/sports/{sport_id}")
def delete_sport(
    sport_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> dict[str, str]:
    db_sport = db.query(models.Sport).filter(models.Sport.id == sport_id).first()
    if db_sport is None:
        raise HTTPException(status_code=404, detail="Sport not found")
    position_ids = [
        pid
        for (pid,) in db.query(models.Position.id)
        .filter(models.Position.sport_id == sport_id)
        .all()
    ]
    if position_ids:
        db.query(models.Athlete).filter(models.Athlete.position_id.in_(position_ids)).update(
            {models.Athlete.position_id: None},
            synchronize_session=False,
        )
        db.query(models.Position).filter(models.Position.sport_id == sport_id).delete(
            synchronize_session=False,
        )
    db.query(models.Athlete).filter(models.Athlete.sport_id == sport_id).update(
        {models.Athlete.sport_id: None},
        synchronize_session=False,
    )
    db.delete(db_sport)
    db.commit()
    return {"detail": "Sport deleted"}


@app.get("/positions", response_model=list[schemas.PositionResponse])
def list_positions(
    sport_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> list[models.Position]:
    query = db.query(models.Position)
    if sport_id is not None:
        if db.query(models.Sport).filter(models.Sport.id == sport_id).first() is None:
            raise HTTPException(status_code=404, detail="Sport not found")
        query = query.filter(models.Position.sport_id == sport_id)
    return query.order_by(models.Position.name.asc()).all()


@app.post("/positions", response_model=schemas.PositionResponse)
def create_position(
    position: schemas.PositionCreate,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> models.Position:
    if db.query(models.Sport).filter(models.Sport.id == position.sport_id).first() is None:
        raise HTTPException(status_code=404, detail="Sport not found")
    existing = (
        db.query(models.Position)
        .filter(
            models.Position.sport_id == position.sport_id,
            models.Position.name == position.name,
        )
        .first()
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="Position already exists for this sport")
    db_position = models.Position(sport_id=position.sport_id, name=position.name)
    db.add(db_position)
    db.commit()
    db.refresh(db_position)
    return db_position


@app.patch("/positions/{position_id}", response_model=schemas.PositionResponse)
def update_position(
    position_id: int,
    position_update: schemas.PositionUpdate,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> models.Position:
    db_position = db.query(models.Position).filter(models.Position.id == position_id).first()
    if db_position is None:
        raise HTTPException(status_code=404, detail="Position not found")
    update_data = position_update.model_dump(exclude_unset=True)
    next_sport_id = update_data.get("sport_id", db_position.sport_id)
    next_name = update_data.get("name", db_position.name)
    if "sport_id" in update_data and (
        db.query(models.Sport).filter(models.Sport.id == next_sport_id).first() is None
    ):
        raise HTTPException(status_code=404, detail="Sport not found")
    conflict = (
        db.query(models.Position)
        .filter(
            models.Position.sport_id == next_sport_id,
            models.Position.name == next_name,
            models.Position.id != position_id,
        )
        .first()
    )
    if conflict is not None:
        raise HTTPException(status_code=409, detail="Position already exists for this sport")
    for field, value in update_data.items():
        setattr(db_position, field, value)
    db.commit()
    db.refresh(db_position)
    return db_position


@app.delete("/positions/{position_id}")
def delete_position(
    position_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> dict[str, str]:
    db_position = db.query(models.Position).filter(models.Position.id == position_id).first()
    if db_position is None:
        raise HTTPException(status_code=404, detail="Position not found")
    db.query(models.Athlete).filter(models.Athlete.position_id == position_id).update(
        {models.Athlete.position_id: None},
        synchronize_session=False,
    )
    db.delete(db_position)
    db.commit()
    return {"detail": "Position deleted"}


@app.post("/athletes/photo-upload")
async def upload_athlete_photo(
    request: Request,
    file: UploadFile = File(...),
    user: models.User = Depends(auth.get_current_user),
) -> dict[str, str]:
    data = await file.read()
    if len(data) == 0:
        raise HTTPException(status_code=400, detail="El archivo está vacío.")
    if len(data) > ATHLETE_PHOTO_MAX_BYTES:
        max_mb = ATHLETE_PHOTO_MAX_BYTES // (1024 * 1024)
        raise HTTPException(
            status_code=400,
            detail=f"La imagen es demasiado pesada (máximo {max_mb} MB).",
        )
    content_type = file.content_type or ""
    ext = _athlete_photo_extension(content_type, data)
    if ext is None:
        raise HTTPException(
            status_code=400,
            detail="Formato no permitido. Usá JPG, PNG o WebP (no HEIC).",
        )
    filename = f"{user.id}-{uuid.uuid4().hex}{ext}"
    dest = UPLOADS_DIR / filename
    dest.write_bytes(data)
    relative = f"/uploads/athlete-photos/{filename}"
    base = str(request.base_url).rstrip("/")
    return {"photo_url": f"{base}{relative}"}


@app.post("/athletes", response_model=schemas.AthleteResponse)
def create_athlete(
    athlete: schemas.AthleteCreate, db: Session = Depends(get_db), user: models.User = Depends(auth.require_full_session)
) -> schemas.AthleteResponse:
    validate_athlete_relations(
        db,
        user.id,
        athlete.team_id,
        athlete.sport_id,
        athlete.position_id,
        user=user,
    )
    db_athlete = models.Athlete(
        name=athlete.name,
        coach_id=user.id,
        team_id=athlete.team_id,
        sport_id=athlete.sport_id,
        position_id=athlete.position_id,
        sport=athlete.sport,
        height_cm=athlete.height_cm,
        body_weight_kg=athlete.body_weight_kg,
        goal=athlete.goal,
        notes=athlete.notes,
        birth_date=athlete.birth_date,
        injuries=athlete.injuries,
        email=athlete.email,
        phone=athlete.phone,
        photo_url=athlete.photo_url,
        sex=athlete.sex,
    )
    if athlete.sport_id is not None:
        sync_legacy_sport_string(db, db_athlete)
    db.add(db_athlete)
    db.commit()
    db.refresh(db_athlete)
    return serialize_athlete(db_athlete, db)


@app.get("/athletes", response_model=list[schemas.AthleteResponse])
def list_athletes(
    team_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> list[schemas.AthleteResponse]:
    athletes = athlete_query_with_relations(db, user, team_id).all()
    return [serialize_athlete(athlete, db) for athlete in athletes]


@app.get("/athletes/{athlete_id}", response_model=schemas.AthleteResponse)
def get_athlete(
    athlete_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> schemas.AthleteResponse:
    athlete = (
        athlete_query_with_relations(db, user)
        .filter(models.Athlete.id == athlete_id)
        .first()
    )
    if athlete is None:
        raise HTTPException(status_code=404, detail="Athlete not found")
    return serialize_athlete(athlete, db)


@app.patch("/athletes/{athlete_id}", response_model=schemas.AthleteResponse)
def update_athlete(
    athlete_id: int,
    athlete_update: schemas.AthleteUpdate,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> schemas.AthleteResponse:
    db_athlete = db.query(models.Athlete).filter(models.Athlete.id == athlete_id).first()
    if db_athlete is None:
        raise HTTPException(status_code=404, detail="Athlete not found")
    if not access.can_access_coach_data(user, db_athlete.coach_id):
        raise HTTPException(status_code=403, detail="Access denied")

    update_data = athlete_update.model_dump(exclude_unset=True)
    merged_team_id = update_data["team_id"] if "team_id" in update_data else db_athlete.team_id
    merged_sport_id = update_data["sport_id"] if "sport_id" in update_data else db_athlete.sport_id
    merged_position_id = (
        update_data["position_id"] if "position_id" in update_data else db_athlete.position_id
    )
    validate_athlete_relations(
        db,
        user.id,
        merged_team_id,
        merged_sport_id,
        merged_position_id,
        user=user,
    )

    for field, value in update_data.items():
        setattr(db_athlete, field, value)

    if db_athlete.sport_id is not None:
        sync_legacy_sport_string(db, db_athlete)

    db.commit()
    db.refresh(db_athlete)
    return serialize_athlete(db_athlete, db)


@app.delete("/athletes/{athlete_id}")
def delete_athlete(
    athlete_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> dict[str, str]:
    db_athlete = db.query(models.Athlete).filter(models.Athlete.id == athlete_id).first()
    if db_athlete is None:
        raise HTTPException(status_code=404, detail="Athlete not found")
    if not access.can_access_coach_data(user, db_athlete.coach_id):
        raise HTTPException(status_code=403, detail="Access denied")

    db.query(models.JumpLog).filter(models.JumpLog.athlete_id == athlete_id).delete()
    db.query(models.TrainingLog).filter(models.TrainingLog.athlete_id == athlete_id).delete()
    db.query(models.SprintLog).filter(models.SprintLog.athlete_id == athlete_id).delete()
    db.query(models.VamTest).filter(models.VamTest.athlete_id == athlete_id).delete()
    db.query(models.SpeedTest).filter(models.SpeedTest.athlete_id == athlete_id).delete()
    rsa_test_ids = [
        test_id
        for (test_id,) in db.query(models.RsaFatigueTest.id)
        .filter(models.RsaFatigueTest.athlete_id == athlete_id)
        .all()
    ]
    if rsa_test_ids:
        db.query(models.RsaSprintTime).filter(
            models.RsaSprintTime.rsa_fatigue_test_id.in_(rsa_test_ids)
        ).delete(synchronize_session=False)
        db.query(models.RsaFatigueTest).filter(
            models.RsaFatigueTest.athlete_id == athlete_id
        ).delete(synchronize_session=False)
    db.delete(db_athlete)
    db.commit()
    return {"detail": "Athlete deleted"}


def get_owned_training_log(
    log_id: int, db: Session, user: models.User
) -> models.TrainingLog:
    log = db.query(models.TrainingLog).filter(models.TrainingLog.id == log_id).first()
    if log is None:
        raise HTTPException(status_code=404, detail="TrainingLog not found")

    athlete = db.query(models.Athlete).filter(models.Athlete.id == log.athlete_id).first()
    access.assert_can_access_athlete(user, athlete)
    return log


def get_owned_vam_test(
    test_id: int, db: Session, user: models.User
) -> models.VamTest:
    test = db.query(models.VamTest).filter(models.VamTest.id == test_id).first()
    if test is None:
        raise HTTPException(status_code=404, detail="VamTest not found")

    athlete = db.query(models.Athlete).filter(models.Athlete.id == test.athlete_id).first()
    access.assert_can_access_athlete(user, athlete)
    return test


def get_owned_speed_test(
    test_id: int, db: Session, user: models.User
) -> models.SpeedTest:
    test = db.query(models.SpeedTest).filter(models.SpeedTest.id == test_id).first()
    if test is None:
        raise HTTPException(status_code=404, detail="SpeedTest not found")

    athlete = db.query(models.Athlete).filter(models.Athlete.id == test.athlete_id).first()
    access.assert_can_access_athlete(user, athlete)
    return test


def get_owned_rsa_fatigue_test(
    test_id: int, db: Session, user: models.User
) -> models.RsaFatigueTest:
    test = db.query(models.RsaFatigueTest).filter(models.RsaFatigueTest.id == test_id).first()
    if test is None:
        raise HTTPException(status_code=404, detail="RsaFatigueTest not found")

    athlete = db.query(models.Athlete).filter(models.Athlete.id == test.athlete_id).first()
    access.assert_can_access_athlete(user, athlete)
    return test


def list_catalog_exercises(db: Session) -> list[models.Exercise]:
    all_exercises = db.query(models.Exercise).all()
    by_name = {exercise.name: exercise for exercise in all_exercises}
    ordered = [by_name[name] for name in STRENGTH_EXERCISES if name in by_name]
    predefined = set(STRENGTH_EXERCISES)
    extra = sorted(
        [exercise for exercise in all_exercises if exercise.name not in predefined],
        key=lambda exercise: exercise.name.casefold(),
    )
    return ordered + extra


_CATALOG_SEED_NAMES = frozenset(STRENGTH_EXERCISES)


def exercise_allows_patch(exercise: models.Exercise) -> bool:
    """Whether PATCH /exercises/{id} may modify this row (when implemented).

    Only exercises created via POST /exercises (custom names) are editable.
    The 24 seed catalog entries in STRENGTH_EXERCISES must never be patched.
    """
    return exercise.name not in _CATALOG_SEED_NAMES


@app.post("/exercises", response_model=schemas.ExerciseResponse)
def create_exercise(
    payload: schemas.ExerciseCreate,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> models.Exercise:
    existing = (
        db.query(models.Exercise).filter(models.Exercise.name == payload.name).first()
    )
    if existing is not None:
        raise HTTPException(
            status_code=409,
            detail="Ya existe un ejercicio con ese nombre.",
        )

    exercise = models.Exercise(
        name=payload.name,
        formula_type="brzycki",
        rm_coefficient=None,
        percentage_curve=payload.percentage_curve,
        log_kind=resolve_log_kind_for_exercise_name(payload.name),
    )
    db.add(exercise)
    db.commit()
    db.refresh(exercise)
    return exercise


@app.get("/exercises", response_model=list[schemas.ExerciseResponse])
def list_exercises(db: Session = Depends(get_db)) -> list[models.Exercise]:
    return list_catalog_exercises(db)


@app.get("/exercises/{exercise_id}", response_model=schemas.ExerciseResponse)
def get_exercise(
    exercise_id: int, db: Session = Depends(get_db)
) -> models.Exercise:
    exercise = (
        db.query(models.Exercise).filter(models.Exercise.id == exercise_id).first()
    )
    if exercise is None:
        raise HTTPException(status_code=404, detail="Ejercicio no encontrado.")
    return exercise


def _resolve_training_log_values(
    exercise: models.Exercise,
    weight: float,
    reps: int,
    pull_up_modality: str | None,
) -> tuple[float, int, float | None, str | None]:
    log_kind = resolve_log_kind_for_exercise_name(exercise.name)
    if log_kind == LOG_KIND_PULL_UP:
        if pull_up_modality not in PULL_UP_MODALITIES:
            raise HTTPException(
                status_code=400,
                detail="Elegí modalidad de dominadas: banda, peso corporal o lastre.",
            )
        if pull_up_modality in ("bodyweight", "band"):
            weight_val = 0.0
        elif not math.isfinite(weight) or weight <= 0:
            raise HTTPException(
                status_code=400,
                detail="Ingresá la carga en kg (mayor a 0).",
            )
        else:
            weight_val = float(weight)
        return weight_val, reps, None, pull_up_modality

    if pull_up_modality is not None:
        raise HTTPException(
            status_code=400,
            detail="La modalidad de dominadas no aplica a este ejercicio.",
        )
    if not math.isfinite(weight) or weight <= 0:
        raise HTTPException(status_code=400, detail="El peso debe ser mayor a 0")
    try:
        estimated_rm = round(compute_estimated_rm(weight, reps, exercise), 2)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return float(weight), reps, estimated_rm, None


@app.post("/logs", response_model=schemas.TrainingLogResponse)
def create_log(
    log: schemas.TrainingLogCreate, db: Session = Depends(get_db), user: models.User = Depends(auth.require_full_session)
) -> models.TrainingLog:
    athlete = db.query(models.Athlete).filter(models.Athlete.id == log.athlete_id).first()
    access.assert_can_access_athlete(user, athlete)
    
    exercise = get_exercise_for_log(db, log.exercise_id)
    if exercise is None:
        raise HTTPException(status_code=404, detail="Exercise not found")
    weight, reps, estimated_rm, pull_up_modality = _resolve_training_log_values(
        exercise,
        log.weight,
        log.reps,
        log.pull_up_modality,
    )
    db_log = models.TrainingLog(
        athlete_id=log.athlete_id,
        exercise_id=log.exercise_id,
        date=log.date,
        weight=weight,
        reps=reps,
        estimated_rm=estimated_rm,
        pull_up_modality=pull_up_modality,
    )
    db.add(db_log)
    db.commit()
    db.refresh(db_log)
    return db_log


@app.get("/logs", response_model=list[schemas.TrainingLogResponse])
def list_logs(db: Session = Depends(get_db), user: models.User = Depends(auth.require_full_session)) -> list[models.TrainingLog]:
    return access.training_logs_query(db, user).all()


@app.patch("/logs/{log_id}", response_model=schemas.TrainingLogResponse)
def update_log(
    log_id: int,
    log_update: schemas.TrainingLogUpdate,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> models.TrainingLog:
    db_log = get_owned_training_log(log_id, db, user)

    update_data = log_update.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(status_code=400, detail="No fields to update")

    for field, value in update_data.items():
        setattr(db_log, field, value)

    if (
        "weight" in update_data
        or "reps" in update_data
        or "pull_up_modality" in update_data
    ):
        exercise = get_exercise_for_log(db, db_log.exercise_id)
        if exercise is None:
            raise HTTPException(status_code=404, detail="Exercise not found")
        weight, reps, estimated_rm, pull_up_modality = _resolve_training_log_values(
            exercise,
            db_log.weight,
            db_log.reps,
            db_log.pull_up_modality,
        )
        db_log.weight = weight
        db_log.reps = reps
        db_log.estimated_rm = estimated_rm
        db_log.pull_up_modality = pull_up_modality

    db.commit()
    db.refresh(db_log)
    return db_log


@app.delete("/logs/{log_id}")
def delete_log(
    log_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> dict[str, str]:
    db_log = get_owned_training_log(log_id, db, user)
    db.delete(db_log)
    db.commit()
    return {"detail": "TrainingLog deleted"}


@app.get("/logs/{log_id}/percentages")
def get_log_percentages(
    log_id: int, db: Session = Depends(get_db), user: models.User = Depends(auth.require_full_session)
) -> list[dict[str, float | int]]:
    log = db.query(models.TrainingLog).filter(models.TrainingLog.id == log_id).first()
    if log is None:
        raise HTTPException(status_code=404, detail="TrainingLog not found")
    
    athlete = db.query(models.Athlete).filter(models.Athlete.id == log.athlete_id).first()
    access.assert_can_access_athlete(user, athlete)

    exercise = db.query(models.Exercise).filter(models.Exercise.id == log.exercise_id).first()
    if log.estimated_rm is None:
        raise HTTPException(status_code=404, detail="Este registro no tiene tabla de %RM.")
    return build_percentage_table(float(log.estimated_rm), exercise=exercise)


@app.get("/athletes/{athlete_id}/progress/{exercise_id}")
def get_athlete_progress(
    athlete_id: int, exercise_id: int, db: Session = Depends(get_db), user: models.User = Depends(auth.require_full_session)
) -> dict[str, object]:
    athlete = db.query(models.Athlete).filter(models.Athlete.id == athlete_id).first()
    access.assert_can_access_athlete(user, athlete)
    
    exercise = db.query(models.Exercise).filter(models.Exercise.id == exercise_id).first()
    exercise_name = exercise.name if exercise else "Unknown Exercise"

    logs = (
        db.query(models.TrainingLog)
        .filter(
            models.TrainingLog.athlete_id == athlete_id,
            models.TrainingLog.exercise_id == exercise_id,
        )
        .order_by(models.TrainingLog.date.asc())
        .all()
    )

    return {
        "exercise": exercise_name,
        "log_kind": exercise.log_kind if exercise else LOG_KIND_RM_ESTIMATED,
        "history": [
            {
                "date": log.date,
                "estimated_rm": (
                    round(float(log.estimated_rm), 2)
                    if log.estimated_rm is not None
                    else None
                ),
                "weight": log.weight,
                "reps": log.reps,
                "pull_up_modality": log.pull_up_modality,
            }
            for log in logs
        ],
    }


@app.get("/athletes/{athlete_id}/exercises/{exercise_id}/percentage-table")
def get_exercise_percentage_table_best_rm(
    athlete_id: int,
    exercise_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> dict[str, object]:
    """Tabla %RM usando el mejor RM histórico del atleta en el ejercicio (presentación)."""
    athlete = db.query(models.Athlete).filter(models.Athlete.id == athlete_id).first()
    access.assert_can_access_athlete(user, athlete)

    exercise = db.query(models.Exercise).filter(models.Exercise.id == exercise_id).first()
    if exercise is None:
        raise HTTPException(status_code=404, detail="Exercise not found")

    logs = (
        db.query(models.TrainingLog)
        .filter(
            models.TrainingLog.athlete_id == athlete_id,
            models.TrainingLog.exercise_id == exercise_id,
        )
        .all()
    )
    if not logs:
        raise HTTPException(status_code=404, detail="No training logs for this exercise")

    rm_values = [float(log.estimated_rm) for log in logs if log.estimated_rm is not None]
    if not rm_values:
        raise HTTPException(
            status_code=404,
            detail="No hay RM estimado para este ejercicio.",
        )
    best_rm = max(rm_values)
    percentages = build_percentage_table(best_rm, exercise=exercise)

    return {
        "exercise": exercise.name,
        "reference_rm": round(best_rm, 2),
        "reference_rm_source": "best_historical",
        "percentage_curve": exercise.percentage_curve,
        "percentages": [
            {
                "percentage": row["percentage"],
                "reps": row["reps"],
                "weight": row["weight"],
                "rir_plus_1": row["rir_plus_1"],
                "rir_plus_2": row["rir_plus_2"],
                "rir_plus_3": row["rir_plus_3"],
            }
            for row in percentages
        ],
    }


@app.get("/logs/{log_id}/summary")
def get_log_summary(log_id: int, db: Session = Depends(get_db), user: models.User = Depends(auth.require_full_session)) -> dict[str, object]:
    log = db.query(models.TrainingLog).filter(models.TrainingLog.id == log_id).first()
    if log is None:
        raise HTTPException(status_code=404, detail="TrainingLog not found")

    athlete = db.query(models.Athlete).filter(models.Athlete.id == log.athlete_id).first()
    access.assert_can_access_athlete(user, athlete)

    exercise = db.query(models.Exercise).filter(models.Exercise.id == log.exercise_id).first()
    exercise_name = exercise.name if exercise else "Unknown Exercise"

    if log.estimated_rm is None:
        raise HTTPException(status_code=404, detail="Este registro no tiene tabla de %RM.")

    percentages = build_percentage_table(float(log.estimated_rm), exercise=exercise)

    return {
        "exercise": exercise_name,
        "weight": log.weight,
        "reps": log.reps,
        "date": log.date,
        "estimated_rm": round(float(log.estimated_rm), 2),
        "pull_up_modality": log.pull_up_modality,
        "percentage_curve": exercise.percentage_curve if exercise else None,
        "percentages": [
            {
                "percentage": row["percentage"],
                "reps": row["reps"],
                "weight": row["weight"],
                "rir_plus_1": row["rir_plus_1"],
                "rir_plus_2": row["rir_plus_2"],
                "rir_plus_3": row["rir_plus_3"],
            }
            for row in percentages
        ],
    }


# ─── Sprint Tracking Endpoints ──────────────────────────────────────────────

def validate_sprint_values(distance: float, time_seconds: float) -> None:
    if not math.isfinite(distance) or not math.isfinite(time_seconds):
        raise HTTPException(status_code=400, detail="Los valores deben ser números válidos")
    if distance <= 0:
        raise HTTPException(status_code=400, detail="La distancia debe ser mayor a 0")
    if time_seconds <= 0:
        raise HTTPException(status_code=400, detail="El tiempo debe ser mayor a 0")


def safe_average_speed(distance: float, time_seconds: float) -> float:
    if time_seconds <= 0 or not math.isfinite(distance) or not math.isfinite(time_seconds):
        return 0.0
    speed = distance / time_seconds
    return round(speed, 2) if math.isfinite(speed) else 0.0


def classify_fatigue(fatigue_percent: float) -> tuple[str, str]:
    if fatigue_percent < 3:
        return "Excelente", "emerald"
    if fatigue_percent < 5:
        return "Normal", "blue"
    return "Fatiga alta", "orange"


def session_rating(score: float) -> str:
    if score >= 85:
        return "Excelente sesión"
    if score >= 70:
        return "Buena"
    if score >= 50:
        return "Fatiga"
    return "Mala recuperación"


def compute_sprint_metrics(log: models.SprintLog, sprint_logs: list[models.SprintLog]) -> dict[str, object]:
    average_speed = safe_average_speed(float(log.distance), float(log.time_seconds))
    same_distance_logs = [l for l in sprint_logs if l.distance == log.distance]
    pr_time_value = min(l.time_seconds for l in same_distance_logs) if same_distance_logs else None
    is_pr = pr_time_value == log.time_seconds
    sorted_by_time = sorted(same_distance_logs, key=lambda l: l.time_seconds)
    previous_pr = sorted_by_time[1].time_seconds if len(sorted_by_time) > 1 else None
    improvement_percent = None
    if previous_pr and is_pr:
        improvement_percent = ((previous_pr - log.time_seconds) / previous_pr) * 100
    if same_distance_logs and len(same_distance_logs) > 1:
        best_time = min(l.time_seconds for l in same_distance_logs)
        worst_time = max(l.time_seconds for l in same_distance_logs)
        fatigue_percent = ((worst_time - best_time) / best_time) * 100
    else:
        fatigue_percent = 0.0
    fatigue_level, fatigue_color = classify_fatigue(fatigue_percent)
    return {
        "id": log.id,
        "athlete_id": log.athlete_id,
        "distance": log.distance,
        "time_seconds": log.time_seconds,
        "date": log.date,
        "notes": log.notes,
        "average_speed": round(average_speed, 2),
        "pr_time": pr_time_value,
        "is_pr": is_pr,
        "improvement_percent": round(improvement_percent, 1) if improvement_percent else None,
        "previous_pr_time": previous_pr,
        "fatigue_percent": round(fatigue_percent, 1),
        "fatigue_level": fatigue_level,
        "fatigue_color": fatigue_color,
    }


@app.post("/sprint-logs")
def create_sprint_log(
    sprint_log: schemas.SprintLogCreate, db: Session = Depends(get_db), user: models.User = Depends(auth.require_full_session)
) -> dict[str, object]:
    athlete = db.query(models.Athlete).filter(models.Athlete.id == sprint_log.athlete_id).first()
    access.assert_can_access_athlete(user, athlete)

    validate_sprint_values(float(sprint_log.distance), float(sprint_log.time_seconds))

    db_sprint_log = models.SprintLog(
        athlete_id=sprint_log.athlete_id,
        distance=sprint_log.distance,
        time_seconds=sprint_log.time_seconds,
        date=sprint_log.date,
        notes=sprint_log.notes,
    )
    db.add(db_sprint_log)
    db.commit()
    db.refresh(db_sprint_log)

    all_logs = (
        db.query(models.SprintLog)
        .filter(models.SprintLog.athlete_id == sprint_log.athlete_id)
        .all()
    )
    return compute_sprint_metrics(db_sprint_log, all_logs)


@app.get("/athletes/{athlete_id}/sprint-logs", response_model=list[dict[str, object]])
def get_athlete_sprint_logs(
    athlete_id: int, db: Session = Depends(get_db), user: models.User = Depends(auth.require_full_session)
) -> list[dict[str, object]]:
    athlete = db.query(models.Athlete).filter(models.Athlete.id == athlete_id).first()
    access.assert_can_access_athlete(user, athlete)
    
    sprint_logs = (
        db.query(models.SprintLog)
        .filter(models.SprintLog.athlete_id == athlete_id)
        .order_by(models.SprintLog.date.asc())
        .all()
    )
    
    return [compute_sprint_metrics(log, sprint_logs) for log in sprint_logs]


# [NEW] Session Quality Score endpoint
@app.get("/athletes/{athlete_id}/sprint-session-score")
def get_sprint_session_score(
    athlete_id: int, date: str, db: Session = Depends(get_db), user: models.User = Depends(auth.require_full_session)
) -> dict[str, object]:
    """Calculate quality score for a specific training session (day)"""
    athlete = db.query(models.Athlete).filter(models.Athlete.id == athlete_id).first()
    access.assert_can_access_athlete(user, athlete)
    
    from datetime import datetime as dt
    session_date = dt.strptime(date, "%Y-%m-%d").date()
    
    session_logs = (
        db.query(models.SprintLog)
        .filter(
            models.SprintLog.athlete_id == athlete_id,
            models.SprintLog.date == session_date
        )
        .all()
    )
    
    if not session_logs:
        return {
            "score": 0,
            "rating": "Sin datos",
            "consistency": 0,
            "avg_fatigue": 0,
            "has_pr": False,
            "sprint_count": 0,
        }
    
    # Get all sprints for fatigue calculations
    all_logs = (
        db.query(models.SprintLog)
        .filter(models.SprintLog.athlete_id == athlete_id)
        .all()
    )
    
    # Calculate metrics for session
    speeds = []
    fatigue_values = []
    has_pr = False
    
    for log in session_logs:
        speed = safe_average_speed(float(log.distance), float(log.time_seconds))
        speeds.append(speed)
        
        # Check if is PR for distance
        same_distance_logs = [l for l in all_logs if l.distance == log.distance]
        pr_time = min([l.time_seconds for l in same_distance_logs]) if same_distance_logs else None
        if pr_time == log.time_seconds:
            has_pr = True
        
        # Fatiga for this distance
        if same_distance_logs and len(same_distance_logs) > 1:
            best_time = min([l.time_seconds for l in same_distance_logs])
            worst_time = max([l.time_seconds for l in same_distance_logs])
            fatigue = ((worst_time - best_time) / best_time) * 100
            fatigue_values.append(fatigue)
    
    # Consistency: inverse of std dev
    if len(speeds) > 1:
        import statistics
        std_dev = statistics.stdev(speeds)
        consistency = max(0, 100 - (std_dev * 20))  # Normalize
    else:
        consistency = 100
    
    # Average fatigue
    avg_fatigue = sum(fatigue_values) / len(fatigue_values) if fatigue_values else 0
    
    # Calculate score (0-100)
    consistency_weight = 0.3
    fatigue_weight = 0.3
    pr_weight = 0.4
    
    fatigue_score = max(0, 100 - avg_fatigue * 10)  # Higher fatigue = lower score
    pr_bonus = 20 if has_pr else 0
    
    score = (
        (consistency * consistency_weight) +
        (fatigue_score * fatigue_weight) +
        (pr_bonus * pr_weight)
    )
    score = min(100, max(0, score))
    
    return {
        "score": round(score, 1),
        "rating": session_rating(score),
        "consistency": round(consistency, 1),
        "avg_fatigue": round(avg_fatigue, 1),
        "has_pr": has_pr,
        "sprint_count": len(session_logs),
    }


# ─── VAM Endpoints ──────────────────────────────────────────────


@app.get("/reference/yoyo-levels", response_model=list[schemas.YoyoLevelItem])
def get_yoyo_levels(
    user: models.User = Depends(auth.require_full_session),
) -> list:
    """Devuelve la tabla oficial Yo-Yo RI1 (nivel → velocidad) desde YOYO_RI1_TABLE."""
    return [
        {"nivel": nivel, "velocidad_kmh": velocidad}
        for nivel, velocidad in sorted(vam_calculator.YOYO_RI1_TABLE.items())
    ]


@app.post("/vam-tests", response_model=schemas.VamTestResponse)
def create_vam_test(
    data: schemas.VamTestInput,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session)
) -> dict:
    """
    Recibe los datos del test, calcula VAM, persiste en DB,
    y retorna la VAM calculada + todas las zonas + tiempos de sprint.
    """
    # Verify athlete ownership
    athlete = db.query(models.Athlete).filter(models.Athlete.id == data.athlete_id).first()
    access.assert_can_access_athlete(user, athlete)
    
    try:
        # Calculate VAM from test data
        vam_values = vam_calculator.calculate_vam_from_test(
            data.test_type, data.value1, data.value2
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    # Create and persist VamTest record
    db_vam_test = models.VamTest(
        athlete_id=data.athlete_id,
        date=data.date,
        test_type=data.test_type,
        vam_mpm=vam_values["vam_mpm"],
        vam_kmh=vam_values["vam_kmh"],
        vam_ms=vam_values["vam_ms"],
        notes=data.notes,
    )
    db.add(db_vam_test)
    db.commit()
    db.refresh(db_vam_test)
    
    # Calculate zones and sprint times
    zonas = vam_calculator.calculate_zones(vam_values["vam_mpm"])
    tiempos_sprint = vam_calculator.calculate_sprint_times(vam_values["vam_ms"])
    
    return {
        "id": db_vam_test.id,
        "athlete_id": db_vam_test.athlete_id,
        "date": db_vam_test.date,
        "test_type": db_vam_test.test_type,
        "vam_mpm": db_vam_test.vam_mpm,
        "vam_kmh": db_vam_test.vam_kmh,
        "vam_ms": db_vam_test.vam_ms,
        "ritmo_str": vam_calculator._format_pace_from_kmh(db_vam_test.vam_kmh),
        "notes": db_vam_test.notes,
        "zonas": zonas,
        "tiempos_sprint": tiempos_sprint,
    }


@app.get("/athletes/{athlete_id}/vam-tests", response_model=list[schemas.VamTestSummary])
def list_vam_tests(
    athlete_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session)
) -> list:
    """Lista todos los tests VAM del atleta, ordenados por fecha desc."""
    # Verify athlete ownership
    athlete = db.query(models.Athlete).filter(models.Athlete.id == athlete_id).first()
    access.assert_can_access_athlete(user, athlete)
    
    tests = (
        db.query(models.VamTest)
        .filter(models.VamTest.athlete_id == athlete_id)
        .order_by(models.VamTest.date.desc())
        .all()
    )

    return [
        {
            "id": test.id,
            "athlete_id": test.athlete_id,
            "date": test.date,
            "test_type": test.test_type,
            "vam_kmh": test.vam_kmh,
            "ritmo_str": vam_calculator._format_pace_from_kmh(test.vam_kmh),
        }
        for test in tests
    ]


def format_seconds_to_pace(seconds: float) -> str:
    if not math.isfinite(seconds) or seconds <= 0:
        return "0:00"

    minutes = int(seconds // 60)
    remaining = int(round(seconds - (minutes * 60)))
    if remaining == 60:
        minutes += 1
        remaining = 0
    return f"{minutes}:{remaining:02d}"


def build_dashboard_zones(zones: list[dict]) -> list[dict]:
    converted = []
    for zone in zones:
        converted.append({
            "zona": zone["zona"],
            "intensidad": zone["intensidad"],
            "pct_min": zone["pct_min"],
            "pct_max": zone["pct_max"],
            "vel_min_kmh": zone["vel_min_kmh"],
            "vel_max_kmh": zone["vel_max_kmh"],
            "velocidad_ms": zone["velocidad_ms"],
            "velocidad_kmh": zone["velocidad_kmh"],
            "ritmo_min": format_seconds_to_pace(zone["ritmo_min_seg"]),
            "ritmo_max": format_seconds_to_pace(zone["ritmo_max_seg"]),
        })
    return converted


def build_vam_test_zones(zones: list[dict]) -> list[dict]:
    """Convert raw zones for VamTestResponse (keeps ritmo_min_seg/ritmo_max_seg as numbers)."""
    converted = []
    for zone in zones:
        converted.append({
            "zona": zone["zona"],
            "intensidad": zone["intensidad"],
            "pct_min": zone["pct_min"],
            "pct_max": zone["pct_max"],
            "velocidad_ms": zone["velocidad_ms"],
            "velocidad_kmh": zone["velocidad_kmh"],
            "vel_min_kmh": zone["vel_min_kmh"],
            "vel_max_kmh": zone["vel_max_kmh"],
            "ritmo_min_seg": zone["ritmo_min_seg"],
            "ritmo_max_seg": zone["ritmo_max_seg"],
        })
    return converted


def get_best_vam_test(tests: list[models.VamTest]) -> models.VamTest:
    return max(tests, key=lambda test: (test.vam_kmh, test.date))


def convert_units(value: float, from_unit: str) -> dict[str, float | str]:
    from_unit = from_unit.lower()
    if from_unit == "kmh":
        kmh = value
    elif from_unit == "mpm":
        kmh = 60.0 / value if value > 0 else 0.0
    elif from_unit == "ms":
        kmh = value * 3.6
    else:
        raise HTTPException(status_code=400, detail="from_unit debe ser kmh, mpm o ms")

    mpm = 60.0 / kmh if kmh > 0 else 0.0
    ms = kmh / 3.6
    mpm_str = format_seconds_to_pace(3600 / kmh) if kmh > 0 else "0:00"

    return {
        "kmh": round(kmh, 2),
        "mpm": round(mpm, 2),
        "mpm_str": mpm_str,
        "ms": round(ms, 2),
    }
    return max(tests, key=lambda test: (test.vam_kmh, test.date))


@app.get("/vam-tests/{test_id}", response_model=schemas.VamTestResponse)
def get_vam_test(
    test_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session)
) -> dict:
    """Retorna un test VAM con sus zonas y tiempos calculados."""
    test = db.query(models.VamTest).filter(models.VamTest.id == test_id).first()
    if not test:
        raise HTTPException(status_code=404, detail="VamTest not found")
    
    # Verify athlete ownership
    athlete = db.query(models.Athlete).filter(models.Athlete.id == test.athlete_id).first()
    access.assert_can_access_athlete(user, athlete)
    
    # Calculate zones and sprint times
    zonas = build_vam_test_zones(vam_calculator.calculate_zones(test.vam_mpm))
    tiempos_sprint = vam_calculator.calculate_sprint_times(test.vam_ms)
    
    return {
        "id": test.id,
        "athlete_id": test.athlete_id,
        "date": test.date,
        "test_type": test.test_type,
        "vam_mpm": test.vam_mpm,
        "vam_kmh": test.vam_kmh,
        "vam_ms": test.vam_ms,
        "ritmo_str": vam_calculator._format_pace_from_kmh(test.vam_kmh),
        "notes": test.notes,
        "zonas": zonas,
        "tiempos_sprint": tiempos_sprint,
    }


@app.delete("/vam-tests/{test_id}")
def delete_vam_test(
    test_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> dict[str, str]:
    db_test = get_owned_vam_test(test_id, db, user)
    db.delete(db_test)
    db.commit()
    return {"detail": "VamTest deleted"}


@app.get("/athletes/{athlete_id}/vam-progress")
def get_vam_progress(
    athlete_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session)
) -> dict:
    """
    Retorna el historial de VAM del atleta para graficar progresión.
    Respuesta: {"athlete_id": int, "history": [{"date", "vam_kmh", "test_type"}]}
    """
    # Verify athlete ownership
    athlete = db.query(models.Athlete).filter(models.Athlete.id == athlete_id).first()
    access.assert_can_access_athlete(user, athlete)
    
    tests = (
        db.query(models.VamTest)
        .filter(models.VamTest.athlete_id == athlete_id)
        .order_by(models.VamTest.date.asc())
        .all()
    )
    
    history = [
        {
            "date": test.date,
            "vam_kmh": test.vam_kmh,
            "test_type": test.test_type,
        }
        for test in tests
    ]
    
    return {
        "athlete_id": athlete_id,
        "history": history,
    }


@app.get("/athletes/{athlete_id}/velocity-dashboard", response_model=schemas.VelocityDashboard)
def get_velocity_dashboard(
    athlete_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session)
) -> dict:
    """Retorna el dashboard de velocidad completo usando siempre el mejor VAM registrado."""
    try:
        athlete = db.query(models.Athlete).filter(models.Athlete.id == athlete_id).first()
        access.assert_can_access_athlete(user, athlete)

        tests = (
            db.query(models.VamTest)
            .filter(models.VamTest.athlete_id == athlete_id)
            .all()
        )
        # Tempo/RST/SIT: preferencia persistente del atleta, si no → más veloz
        reference_speed_test = resolve_speed_test_for_intervals(db, athlete)

        if not tests:
            if not reference_speed_test:
                raise HTTPException(status_code=404, detail="No tests found for athlete")

            vel_kmh = speed_test_mss_kmh(reference_speed_test)
            vel_mpm = (vel_kmh * 1000) / 60
            vel_ms = vel_kmh / 3.6
            best_test_data = {
                "test_type": "speed_test",
                "date": reference_speed_test.date,
                "vam_kmh": vel_kmh,
                "vam_mpm": round(vel_mpm, 2),
                "vam_ms": round(vel_ms, 2),
                "vam_mpm_formatted": format_seconds_to_pace(3600 / vel_kmh) if vel_kmh > 0 else "0:00",
            }

            interval_tables = {
                "from_vam": None,
                "from_30_15": None,
                "from_yoyo": None,
                "from_speed_test": vam_calculator.calculate_interval_table(vel_kmh, "speed_test"),
            }

            return {
                "athlete_id": athlete_id,
                "best_test": best_test_data,
                "all_tests_summary": [],
                "zones_source": {"available": False, "test_type": None, "vam_kmh": None},
                "training_zones": [],
                "interval_tables": interval_tables,
                "sprint_reference": vam_calculator.calculate_sprint_times(vel_ms),
                "unit_conversions": {
                    "vam_kmh": vel_kmh,
                    "vam_mpm": round(vel_mpm, 2),
                    "vam_ms": round(vel_ms, 2),
                    "vam_mpm_formatted": best_test_data["vam_mpm_formatted"],
                },
                "preferred_speed_test_id": athlete.preferred_speed_test_id,
                "speed_test_reference_id": reference_speed_test.id,
            }

        best_test = get_best_vam_test(tests)
        best_test_data = {
            "test_type": best_test.test_type,
            "date": best_test.date,
            "vam_kmh": best_test.vam_kmh,
            "vam_mpm": best_test.vam_mpm,
            "vam_ms": best_test.vam_ms,
            "vam_mpm_formatted": format_seconds_to_pace(3600 / best_test.vam_kmh) if best_test.vam_kmh > 0 else "0:00",
        }

        all_tests_summary = [
            {
                "test_type": test.test_type,
                "date": test.date,
                "vam_kmh": test.vam_kmh,
            }
            for test in sorted(tests, key=lambda test: test.date, reverse=True)
        ]

        vam_tests = [test for test in tests if test.test_type in {"vam_2000m", "vam_5min"}]
        best_vam_source_test = get_best_vam_test(vam_tests) if vam_tests else None
        if best_vam_source_test:
            zones_source = {
                "available": True,
                "test_type": best_vam_source_test.test_type,
                "vam_kmh": best_vam_source_test.vam_kmh,
            }
            training_zones = build_dashboard_zones(vam_calculator.calculate_zones(best_vam_source_test.vam_mpm))
        else:
            zones_source = {"available": False, "test_type": None, "vam_kmh": None}
            training_zones = []

        best_30_15_test = max((test for test in tests if test.test_type == "test_30_15_ift"), key=lambda test: (test.vam_kmh, test.date), default=None)
        best_yoyo_test = max((test for test in tests if test.test_type == "yoyo_ri1"), key=lambda test: (test.vam_kmh, test.date), default=None)

        interval_tables = {
            "from_vam": vam_calculator.calculate_interval_table(best_vam_source_test.vam_kmh, "vam") if best_vam_source_test else None,
            "from_30_15": vam_calculator.calculate_interval_table(best_30_15_test.vam_kmh, "30_15") if best_30_15_test else None,
            "from_yoyo": vam_calculator.calculate_interval_table(best_yoyo_test.vam_kmh, "yoyo") if best_yoyo_test else None,
            "from_speed_test": (
                vam_calculator.calculate_interval_table(
                    speed_test_mss_kmh(reference_speed_test),
                    "speed_test",
                )
                if reference_speed_test
                else None
            ),
        }

        sprint_reference = vam_calculator.calculate_sprint_times(best_test.vam_ms)

        unit_conversions = {
            "vam_kmh": best_test.vam_kmh,
            "vam_mpm": best_test.vam_mpm,
            "vam_ms": best_test.vam_ms,
            "vam_mpm_formatted": best_test_data["vam_mpm_formatted"],
        }

        return {
            "athlete_id": athlete_id,
            "best_test": best_test_data,
            "all_tests_summary": all_tests_summary,
            "zones_source": zones_source,
            "training_zones": training_zones,
            "interval_tables": interval_tables,
            "sprint_reference": sprint_reference,
            "unit_conversions": unit_conversions,
            "preferred_speed_test_id": athlete.preferred_speed_test_id,
            "speed_test_reference_id": reference_speed_test.id if reference_speed_test else None,
        }
    except HTTPException:
        raise
    except Exception as e:
        print(f"[ERROR] velocity-dashboard: {type(e).__name__}: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/convert-units", response_model=schemas.UnitConversionResponse)
def post_convert_units(
    payload: schemas.UnitConversionRequest,
    user: models.User = Depends(auth.require_full_session)
) -> dict[str, float | str]:
    """Convierte entre km/h, m/min y m/s para el picker de la UI."""
    return convert_units(payload.value, payload.from_unit)


@app.post(
    "/training-sessions/hiit-corto/calculate",
    response_model=schemas.HiitCortoCalculateResponse,
)
def post_calculate_hiit_corto(
    payload: schemas.HiitCortoCalculateRequest,
    user: models.User = Depends(auth.require_full_session),
) -> dict:
    """Calcula parámetros de sesión HIIT Corto sin persistencia."""
    try:
        return hiit_corto.calculate_hiit_corto(
            reference_kmh=payload.reference_kmh,
            intensidad_pct_min=payload.intensidad_pct_min,
            intensidad_pct_max=payload.intensidad_pct_max,
            distancia_m=payload.distancia_m,
            reps=payload.reps,
            series=payload.series,
            macro_pausa_min=payload.macro_pausa_min,
            ratio=payload.ratio,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post(
    "/training-sessions/hiit-largo/calculate",
    response_model=schemas.HiitLargoCalculateResponse,
)
def post_calculate_hiit_largo(
    payload: schemas.HiitLargoCalculateRequest,
    user: models.User = Depends(auth.require_full_session),
) -> dict:
    """Calcula parámetros de sesión HIIT Largo sin persistencia."""
    try:
        return hiit_largo.calculate_hiit_largo(
            reference_kmh=payload.reference_kmh,
            intensidad_pct_min=payload.intensidad_pct_min,
            intensidad_pct_max=payload.intensidad_pct_max,
            distancia_m=payload.distancia_m,
            reps=payload.reps,
            series=payload.series,
            macro_pausa_min=payload.macro_pausa_min,
            ratio=payload.ratio,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post(
    "/training-sessions/hiit-continuo-largo/calculate",
    response_model=schemas.HiitContinuoCalculateResponse,
)
def post_calculate_hiit_continuo_largo(
    payload: schemas.HiitContinuoLargoCalculateRequest,
    user: models.User = Depends(auth.require_full_session),
) -> dict:
    """Calcula parámetros de sesión HIIT Continuo Largo sin persistencia."""
    try:
        return hiit_continuo.calculate_hiit_continuo_largo(
            reference_kmh=payload.reference_kmh,
            intensidad_pct_min=payload.intensidad_pct_min,
            intensidad_pct_max=payload.intensidad_pct_max,
            trabajo_min=payload.trabajo_min,
            serie_min=payload.serie_min,
            bloques=payload.bloques,
            macro_pausa_min=payload.macro_pausa_min,
            ratio=payload.ratio,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post(
    "/training-sessions/hiit-continuo-corto/calculate",
    response_model=schemas.HiitContinuoCalculateResponse,
)
def post_calculate_hiit_continuo_corto(
    payload: schemas.HiitContinuoCortoCalculateRequest,
    user: models.User = Depends(auth.require_full_session),
) -> dict:
    """Calcula parámetros de sesión HIIT Continuo Corto sin persistencia."""
    try:
        return hiit_continuo.calculate_hiit_continuo_corto(
            reference_kmh=payload.reference_kmh,
            intensidad_pct_min=payload.intensidad_pct_min,
            intensidad_pct_max=payload.intensidad_pct_max,
            trabajo_s=payload.trabajo_s,
            serie_min=payload.serie_min,
            bloques=payload.bloques,
            macro_pausa_min=payload.macro_pausa_min,
            ratio=payload.ratio,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post(
    "/training-sessions/mas-training/calculate",
    response_model=schemas.MasTrainingCalculateResponse,
)
def post_calculate_mas_training(
    payload: schemas.MasTrainingCalculateRequest,
    user: models.User = Depends(auth.require_full_session),
) -> dict:
    """Calcula parámetros de sesión MAS Training (Largo/Corto) sin persistencia."""
    try:
        return mas_training.calculate_mas_training(
            reference_kmh=payload.reference_kmh,
            intensidad_pct_min=payload.intensidad_pct_min,
            intensidad_pct_max=payload.intensidad_pct_max,
            trabajo_s=payload.trabajo_s,
            serie_min=payload.serie_min,
            bloques=payload.bloques,
            macro_pausa_min=payload.macro_pausa_min,
            ratio=payload.ratio,
            entrenamiento=payload.entrenamiento,
            cod=payload.cod,
            shuttles=payload.shuttles,
            fecha=payload.fecha,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post(
    "/training-sessions/tempo-run/calculate",
    response_model=schemas.TempoRunCalculateResponse,
)
def post_calculate_tempo_run(
    payload: schemas.TempoRunCalculateRequest,
    user: models.User = Depends(auth.require_full_session),
) -> dict:
    """Calcula parámetros de sesión Tempo Run (Extensivo / I. Recovery) sin persistencia."""
    try:
        return tempo_run.calculate_tempo_run(
            reference_kmh=payload.reference_kmh,
            intensidad_pct_min=payload.intensidad_pct_min,
            intensidad_pct_max=payload.intensidad_pct_max,
            distancia_m=payload.distancia_m,
            pausa_m=payload.pausa_m,
            series=payload.series,
            bloques=payload.bloques,
            ratio=payload.ratio,
            entrenamiento=payload.entrenamiento,
            cod=payload.cod,
            shuttles=payload.shuttles,
            fecha=payload.fecha,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


def _build_tempo_run_session_summary(result: dict) -> str:
    """Resumen corto para historial (tipo de entrenamiento va en la columna título)."""
    return training_session_persist.build_session_summary("tempo_run", result)


def _tempo_run_summary_from_row(row: models.TempoRunSession) -> str:
    try:
        payload = json.loads(row.snapshot_json)
        result = payload.get("result")
        if isinstance(result, dict):
            return _build_tempo_run_session_summary(result)
    except (json.JSONDecodeError, TypeError, KeyError):
        pass
    return row.summary


def _saved_summary_from_row(row: models.SavedTrainingSession) -> str:
    try:
        snapshot = json.loads(row.snapshot_json)
        result = snapshot.get("result")
        if isinstance(result, dict):
            return training_session_persist.build_session_summary(row.source, result)
    except (json.JSONDecodeError, TypeError, KeyError):
        pass
    return row.summary


@app.post(
    "/tempo-run-sessions",
    response_model=schemas.TempoRunSessionSummary,
)
def create_tempo_run_session(
    data: schemas.TempoRunSessionSave,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> dict:
    """Persiste una sesión Tempo Run calculada para un atleta."""
    athlete = db.query(models.Athlete).filter(models.Athlete.id == data.athlete_id).first()
    access.assert_can_access_athlete(user, athlete)

    payload = data.payload
    try:
        calculated = tempo_run.calculate_tempo_run(
            reference_kmh=payload.reference_kmh,
            intensidad_pct_min=payload.intensidad_pct_min,
            intensidad_pct_max=payload.intensidad_pct_max,
            distancia_m=payload.distancia_m,
            pausa_m=payload.pausa_m,
            series=payload.series,
            bloques=payload.bloques,
            ratio=payload.ratio,
            entrenamiento=payload.entrenamiento,
            cod=payload.cod,
            shuttles=payload.shuttles,
            fecha=payload.fecha,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    session_date = payload.fecha or calculated.get("fecha")
    if session_date is None:
        raise HTTPException(status_code=400, detail="La fecha de la sesión es obligatoria.")

    summary = _build_tempo_run_session_summary(calculated)
    result_for_json = {
        **calculated,
        "fecha": calculated["fecha"].isoformat() if calculated.get("fecha") is not None else None,
    }
    snapshot_json = json.dumps(
        {"request": payload.model_dump(mode="json"), "result": result_for_json},
        ensure_ascii=False,
    )

    now_utc = datetime.now(timezone.utc).replace(tzinfo=None)
    db_session = models.TempoRunSession(
        athlete_id=data.athlete_id,
        date=session_date,
        entrenamiento=calculated["entrenamiento"],
        reference_kmh=payload.reference_kmh,
        summary=summary,
        snapshot_json=snapshot_json,
        saved_at=now_utc,
    )
    db.add(db_session)
    db.commit()
    db.refresh(db_session)

    return {
        "id": db_session.id,
        "athlete_id": db_session.athlete_id,
        "date": db_session.date,
        "entrenamiento": db_session.entrenamiento,
        "reference_kmh": db_session.reference_kmh,
        "summary": db_session.summary,
    }


TRAINING_SESSION_SOURCE_TEMPO_RUN = "tempo_run"


def _session_history_sort_key(row: dict) -> tuple[datetime, int, int]:
    """Orden: último guardado primero (saved_at real; id solo desempata misma tabla)."""
    saved_at = row.get("saved_at")
    if isinstance(saved_at, datetime):
        base = saved_at
    else:
        session_date = row["date"]
        if isinstance(session_date, datetime):
            base = session_date
        else:
            base = datetime.combine(session_date, datetime.min.time())
    # source tie-break evita mezclar ids entre tempo_run y saved_training_sessions
    source_rank = 0 if row.get("source") == TRAINING_SESSION_SOURCE_TEMPO_RUN else 1
    return (base, row["id"], source_rank)


def _training_sessions_for_athlete(db: Session, athlete_id: int) -> list[dict]:
    """Agrega sesiones guardadas de todas las calculadoras (extensible)."""
    items: list[dict] = []

    tempo_rows = (
        db.query(models.TempoRunSession)
        .filter(models.TempoRunSession.athlete_id == athlete_id)
        .order_by(models.TempoRunSession.date.desc(), models.TempoRunSession.id.desc())
        .all()
    )
    for row in tempo_rows:
        items.append(
            {
                "id": row.id,
                "athlete_id": row.athlete_id,
                "date": row.date,
                "calculator": "Tempo Run",
                "entrenamiento": row.entrenamiento,
                "reference_kmh": row.reference_kmh,
                "summary": _tempo_run_summary_from_row(row),
                "source": TRAINING_SESSION_SOURCE_TEMPO_RUN,
                "saved_at": row.saved_at,
            }
        )

    saved_rows = (
        db.query(models.SavedTrainingSession)
        .filter(models.SavedTrainingSession.athlete_id == athlete_id)
        .order_by(models.SavedTrainingSession.date.desc(), models.SavedTrainingSession.id.desc())
        .all()
    )
    for row in saved_rows:
        calculator = training_session_persist.CALCULATOR_LABELS.get(row.source, row.source)
        items.append(
            {
                "id": row.id,
                "athlete_id": row.athlete_id,
                "date": row.date,
                "calculator": calculator,
                "entrenamiento": row.entrenamiento,
                "reference_kmh": row.reference_kmh,
                "summary": _saved_summary_from_row(row),
                "source": row.source,
                "saved_at": row.saved_at,
            }
        )

    items.sort(key=_session_history_sort_key, reverse=True)
    return items


@app.get(
    "/athletes/{athlete_id}/training-sessions",
    response_model=list[schemas.TrainingSessionHistoryItem],
)
def list_training_sessions(
    athlete_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> list[dict]:
    athlete = db.query(models.Athlete).filter(models.Athlete.id == athlete_id).first()
    access.assert_can_access_athlete(user, athlete)
    return _training_sessions_for_athlete(db, athlete_id)


@app.get(
    "/athletes/{athlete_id}/tempo-run-sessions",
    response_model=list[schemas.TempoRunSessionSummary],
)
def list_tempo_run_sessions(
    athlete_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> list[dict]:
    athlete = db.query(models.Athlete).filter(models.Athlete.id == athlete_id).first()
    access.assert_can_access_athlete(user, athlete)

    sessions = (
        db.query(models.TempoRunSession)
        .filter(models.TempoRunSession.athlete_id == athlete_id)
        .order_by(models.TempoRunSession.date.desc(), models.TempoRunSession.id.desc())
        .all()
    )
    return [
        {
            "id": row.id,
            "athlete_id": row.athlete_id,
            "date": row.date,
            "entrenamiento": row.entrenamiento,
            "reference_kmh": row.reference_kmh,
            "summary": row.summary,
        }
        for row in sessions
    ]


@app.get(
    "/tempo-run-sessions/{session_id}",
    response_model=schemas.TempoRunSessionDetail,
)
def get_tempo_run_session(
    session_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> dict:
    row = db.query(models.TempoRunSession).filter(models.TempoRunSession.id == session_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Sesión no encontrada.")
    athlete = db.query(models.Athlete).filter(models.Athlete.id == row.athlete_id).first()
    access.assert_can_access_athlete(user, athlete)
    try:
        snapshot = json.loads(row.snapshot_json)
    except json.JSONDecodeError as e:
        raise HTTPException(status_code=500, detail="Snapshot de sesión inválido.") from e
    return {
        "id": row.id,
        "athlete_id": row.athlete_id,
        "date": row.date,
        "reference_kmh": row.reference_kmh,
        "snapshot": snapshot,
    }


@app.delete("/tempo-run-sessions/{session_id}")
def delete_tempo_run_session(
    session_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> dict[str, str]:
    row = db.query(models.TempoRunSession).filter(models.TempoRunSession.id == session_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Sesión no encontrada.")
    athlete = db.query(models.Athlete).filter(models.Athlete.id == row.athlete_id).first()
    access.assert_can_access_athlete(user, athlete)
    db.delete(row)
    db.commit()
    return {"status": "deleted"}


@app.post(
    "/saved-training-sessions",
    response_model=schemas.SavedTrainingSessionSummary,
)
def create_saved_training_session(
    data: schemas.SavedTrainingSessionSave,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> dict:
    """Persiste una sesión calculada (MAS, HIIT, RSA, etc.) para un atleta."""
    if data.source not in training_session_persist.VALID_SOURCES:
        raise HTTPException(status_code=400, detail="Tipo de calculadora no soportado.")

    athlete = db.query(models.Athlete).filter(models.Athlete.id == data.athlete_id).first()
    access.assert_can_access_athlete(user, athlete)

    try:
        calculated = training_session_persist.recalculate_training_session(data.source, data.payload)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    reference_kmh = data.payload.get("reference_kmh")
    if reference_kmh is None or not isinstance(reference_kmh, (int, float)):
        raise HTTPException(status_code=400, detail="reference_kmh es obligatorio en el payload.")

    summary = training_session_persist.build_session_summary(data.source, calculated)
    entrenamiento = training_session_persist.entrenamiento_label(data.source, calculated)
    calculator = training_session_persist.CALCULATOR_LABELS.get(data.source, data.source)
    snapshot_json = training_session_persist.build_snapshot_json(data.source, data.payload, calculated)

    now_utc = datetime.now(timezone.utc).replace(tzinfo=None)
    db_session = models.SavedTrainingSession(
        athlete_id=data.athlete_id,
        date=data.date,
        source=data.source,
        entrenamiento=entrenamiento,
        reference_kmh=float(reference_kmh),
        summary=summary,
        snapshot_json=snapshot_json,
        saved_at=now_utc,
    )
    db.add(db_session)
    db.commit()
    db.refresh(db_session)

    return {
        "id": db_session.id,
        "athlete_id": db_session.athlete_id,
        "date": db_session.date,
        "calculator": calculator,
        "entrenamiento": db_session.entrenamiento,
        "reference_kmh": db_session.reference_kmh,
        "summary": db_session.summary,
        "source": db_session.source,
    }


@app.get(
    "/saved-training-sessions/{session_id}",
    response_model=schemas.SavedTrainingSessionDetail,
)
def get_saved_training_session(
    session_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> dict:
    row = (
        db.query(models.SavedTrainingSession)
        .filter(models.SavedTrainingSession.id == session_id)
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Sesión no encontrada.")
    athlete = db.query(models.Athlete).filter(models.Athlete.id == row.athlete_id).first()
    access.assert_can_access_athlete(user, athlete)
    try:
        snapshot = json.loads(row.snapshot_json)
    except json.JSONDecodeError as e:
        raise HTTPException(status_code=500, detail="Snapshot de sesión inválido.") from e
    return {
        "id": row.id,
        "athlete_id": row.athlete_id,
        "date": row.date,
        "reference_kmh": row.reference_kmh,
        "source": row.source,
        "snapshot": snapshot,
    }


@app.delete("/saved-training-sessions/{session_id}")
def delete_saved_training_session(
    session_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> dict[str, str]:
    row = (
        db.query(models.SavedTrainingSession)
        .filter(models.SavedTrainingSession.id == session_id)
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Sesión no encontrada.")
    athlete = db.query(models.Athlete).filter(models.Athlete.id == row.athlete_id).first()
    access.assert_can_access_athlete(user, athlete)
    db.delete(row)
    db.commit()
    return {"status": "deleted"}


@app.post(
    "/training-sessions/rsa/calculate",
    response_model=schemas.RsaCalculateResponse,
)
def post_calculate_rsa(
    payload: schemas.RsaCalculateRequest,
    user: models.User = Depends(auth.require_full_session),
) -> dict:
    """Calcula parámetros de sesión RSA/RST/SIT sin persistencia."""
    try:
        return rsa.calculate_rsa(
            reference_kmh=payload.reference_kmh,
            intensidad_pct_min=payload.intensidad_pct_min,
            intensidad_pct_max=payload.intensidad_pct_max,
            distancia_m=payload.distancia_m,
            reps=payload.reps,
            series=payload.series,
            ratio=payload.ratio,
            entrenamiento=payload.entrenamiento,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ─── Speed Test (MSS) Endpoints ─────────────────────────────────


def speed_test_mss_kmh(test: models.SpeedTest) -> float:
    return speed_calculator.effective_mss_kmh(test.vel_kmh, test.velocidad_pico_kmh)


def build_speed_test_response(test: models.SpeedTest) -> dict:
    mss_kmh = speed_test_mss_kmh(test)
    return {
        "id": test.id,
        "athlete_id": test.athlete_id,
        "date": test.date,
        "distancia_m": test.distancia_m,
        "tiempo_s": test.tiempo_s,
        "vel_kmh": test.vel_kmh,
        "velocidad_pico_kmh": test.velocidad_pico_kmh,
        "mss_kmh": mss_kmh,
        "ritmo_str": vam_calculator._format_pace_from_kmh(test.vel_kmh),
        "notes": test.notes,
    }


def get_best_speed_test(tests: list[models.SpeedTest]) -> models.SpeedTest:
    return max(tests, key=lambda test: (speed_test_mss_kmh(test), test.date))


def query_best_30_15_test(db: Session, athlete_id: int) -> models.VamTest | None:
    """Return the best 30-15 IFT test (highest vam_kmh) for an athlete, or None."""
    tests = (
        db.query(models.VamTest)
        .filter(
            models.VamTest.athlete_id == athlete_id,
            models.VamTest.test_type == "test_30_15_ift",
        )
        .all()
    )
    if not tests:
        return None
    return max(tests, key=lambda test: (test.vam_kmh, test.date))


@app.get("/athletes/{athlete_id}/asr", response_model=schemas.AsrResponse)
def get_athlete_asr(
    athlete_id: int,
    pct_mss: float = Query(default=80, gt=0),
    pct_srr: float = Query(default=60),
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> dict:
    """
    ASR = MSS - IFT, with dual comparative entry by %MSS and %SRR.
    Returns 200 with `missing` when speed test and/or 30-15 IFT are absent.
    """
    athlete = db.query(models.Athlete).filter(models.Athlete.id == athlete_id).first()
    access.assert_can_access_athlete(user, athlete)

    best_speed_test = query_best_speed_test(db, athlete_id)
    best_30_15_test = query_best_30_15_test(db, athlete_id)

    missing: list[str] = []
    if not best_speed_test:
        missing.append("speed_test")
    if not best_30_15_test:
        missing.append("test_30_15_ift")

    if missing:
        return {
            "athlete_id": athlete_id,
            "missing": missing,
            "mss_kmh": None,
            "ift_kmh": None,
            "asr_kmh": None,
            "comparativa_por_mss": None,
            "comparativa_por_srr": None,
        }

    mss_kmh = speed_test_mss_kmh(best_speed_test)
    ift_kmh = best_30_15_test.vam_kmh

    try:
        asr_kmh = asr_calculator.calculate_asr(mss_kmh, ift_kmh)
        from_mss = asr_calculator.calculate_from_pct_mss(mss_kmh, ift_kmh, asr_kmh, pct_mss)
        from_srr = asr_calculator.calculate_from_pct_srr(mss_kmh, ift_kmh, asr_kmh, pct_srr)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {
        "athlete_id": athlete_id,
        "missing": [],
        "mss_kmh": mss_kmh,
        "ift_kmh": ift_kmh,
        "asr_kmh": asr_kmh,
        "comparativa_por_mss": {
            "pct_mss": pct_mss,
            "velocidad_kmh": from_mss["velocidad_kmh"],
            "srr_pct": from_mss["srr_pct"],
        },
        "comparativa_por_srr": {
            "pct_srr": pct_srr,
            "velocidad_kmh": from_srr["velocidad_kmh"],
            "mmss_pct": from_srr["mmss_pct"],
        },
    }


def build_national_table_row(athlete: models.Athlete, db: Session, pct_srr: float) -> dict:
    """Build one National-table row for an athlete (complete or missing)."""
    best_speed_test = query_best_speed_test(db, athlete.id)
    best_30_15_test = query_best_30_15_test(db, athlete.id)

    missing: list[str] = []
    if not best_speed_test:
        missing.append("speed_test")
    if not best_30_15_test:
        missing.append("test_30_15_ift")

    if missing:
        return {
            "athlete_id": athlete.id,
            "nombre": athlete.name,
            "missing": missing,
            "ift_kmh": None,
            "mmss_kmh": None,
            "asr_kmh": None,
            "velocidad_referencia_kmh": None,
            "pct_srr": None,
        }

    mss_kmh = speed_test_mss_kmh(best_speed_test)
    ift_kmh = best_30_15_test.vam_kmh
    asr_kmh = asr_calculator.calculate_asr(mss_kmh, ift_kmh)
    from_srr = asr_calculator.calculate_from_pct_srr(mss_kmh, ift_kmh, asr_kmh, pct_srr)

    return {
        "athlete_id": athlete.id,
        "nombre": athlete.name,
        "missing": [],
        "ift_kmh": ift_kmh,
        "mmss_kmh": mss_kmh,
        "asr_kmh": asr_kmh,
        "velocidad_referencia_kmh": from_srr["velocidad_kmh"],
        "pct_srr": pct_srr,
    }


@app.get("/national-table", response_model=schemas.NationalTableResponse)
def get_national_table(
    pct_srr: float = Query(default=60),
    team_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> dict:
    """
    Tabla Nacional del plantel del coach. Sin team_id: todos sus atletas.
    Con team_id: solo atletas de ese equipo (debe pertenecer al coach).
    """
    athletes = athlete_query_with_relations(db, user, team_id).all()

    try:
        rows = [build_national_table_row(athlete, db, pct_srr) for athlete in athletes]
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {
        "pct_srr": pct_srr,
        "athletes": rows,
    }


@app.get("/national-table/groups", response_model=schemas.NationalTableGroupsResponse)
def get_national_table_groups(
    pct_srr: float = Query(default=60),
    team_id: Optional[int] = Query(default=None),
    cantidad_grupos: int = Query(default=3, ge=1),
    diferencia_pct: float = Query(default=5, ge=0),
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> dict:
    """Tabla Nacional + agrupamiento por velocidad de referencia al %SRR."""
    athletes = athlete_query_with_relations(db, user, team_id).all()

    try:
        rows = [build_national_table_row(athlete, db, pct_srr) for athlete in athletes]
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    complete = [row for row in rows if not row["missing"]]
    sin_datos = [row for row in rows if row["missing"]]

    groupable = [
        {
            "id": row["athlete_id"],
            "nombre": row["nombre"],
            "velocidad_referencia": row["velocidad_referencia_kmh"],
        }
        for row in complete
    ]

    try:
        raw_groups = team_grouping.group_athletes(groupable, cantidad_grupos, diferencia_pct)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    groups = []
    for index, group in enumerate(raw_groups, start=1):
        techo = group[0]["velocidad_referencia"] if group else 0.0
        groups.append({
            "grupo": index,
            "techo_kmh": techo,
            "athletes": [
                {
                    "athlete_id": athlete["id"],
                    "nombre": athlete["nombre"],
                    "velocidad_referencia_kmh": athlete["velocidad_referencia"],
                }
                for athlete in group
            ],
        })

    return {
        "pct_srr": pct_srr,
        "cantidad_grupos": cantidad_grupos,
        "diferencia_pct": diferencia_pct,
        "athletes": rows,
        "groups": groups,
        "sin_datos": sin_datos,
    }


def query_best_speed_test(db: Session, athlete_id: int) -> models.SpeedTest | None:
    """Return the speed test with highest vel_kmh for an athlete, or None."""
    tests = (
        db.query(models.SpeedTest)
        .filter(models.SpeedTest.athlete_id == athlete_id)
        .all()
    )
    if not tests:
        return None
    return get_best_speed_test(tests)


def resolve_speed_test_for_intervals(
    db: Session, athlete: models.Athlete
) -> models.SpeedTest | None:
    """
    SpeedTest usado para Tempo/RST/SIT en velocity-dashboard.
    Si hay preferred_speed_test_id válido del atleta, usa ese; si no, el más veloz.
    """
    if athlete.preferred_speed_test_id is not None:
        preferred = (
            db.query(models.SpeedTest)
            .filter(
                models.SpeedTest.id == athlete.preferred_speed_test_id,
                models.SpeedTest.athlete_id == athlete.id,
            )
            .first()
        )
        if preferred is not None:
            return preferred
    return query_best_speed_test(db, athlete.id)


@app.put(
    "/athletes/{athlete_id}/preferred-speed-test",
    response_model=schemas.PreferredSpeedTestResponse,
)
def set_preferred_speed_test(
    athlete_id: int,
    payload: schemas.PreferredSpeedTestUpdate,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> dict:
    """Fija (o limpia) el SpeedTest de referencia persistente para Tempo/RST/SIT."""
    athlete = db.query(models.Athlete).filter(models.Athlete.id == athlete_id).first()
    access.assert_can_access_athlete(user, athlete)

    if payload.speed_test_id is None:
        athlete.preferred_speed_test_id = None
        db.commit()
        db.refresh(athlete)
        return {
            "athlete_id": athlete_id,
            "preferred_speed_test_id": None,
        }

    speed_test = (
        db.query(models.SpeedTest)
        .filter(models.SpeedTest.id == payload.speed_test_id)
        .first()
    )
    if speed_test is None or speed_test.athlete_id != athlete_id:
        raise HTTPException(
            status_code=400,
            detail="speed_test_id no pertenece a este atleta",
        )

    athlete.preferred_speed_test_id = payload.speed_test_id
    db.commit()
    db.refresh(athlete)
    return {
        "athlete_id": athlete_id,
        "preferred_speed_test_id": athlete.preferred_speed_test_id,
    }


@app.post("/speed-tests", response_model=schemas.SpeedTestResponse)
def create_speed_test(
    data: schemas.SpeedTestInput,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> dict:
    """Create a MSS / speed test from distance (m) and time (s)."""
    athlete = db.query(models.Athlete).filter(models.Athlete.id == data.athlete_id).first()
    access.assert_can_access_athlete(user, athlete)

    try:
        vel_kmh = speed_calculator.calculate_vel_kmh(data.distancia_m, data.tiempo_s)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    db_speed_test = models.SpeedTest(
        athlete_id=data.athlete_id,
        date=data.date,
        distancia_m=data.distancia_m,
        tiempo_s=data.tiempo_s,
        vel_kmh=vel_kmh,
        velocidad_pico_kmh=data.velocidad_pico_kmh,
        notes=data.notes,
    )
    db.add(db_speed_test)
    db.commit()
    db.refresh(db_speed_test)

    return build_speed_test_response(db_speed_test)


@app.get("/athletes/{athlete_id}/speed-tests", response_model=list[schemas.SpeedTestSummary])
def list_speed_tests(
    athlete_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> list[dict]:
    """List all MSS / speed tests for an athlete, newest first."""
    athlete = db.query(models.Athlete).filter(models.Athlete.id == athlete_id).first()
    access.assert_can_access_athlete(user, athlete)

    tests = (
        db.query(models.SpeedTest)
        .filter(models.SpeedTest.athlete_id == athlete_id)
        .order_by(models.SpeedTest.date.desc())
        .all()
    )

    return [build_speed_test_response(test) for test in tests]


@app.delete("/speed-tests/{test_id}")
def delete_speed_test(
    test_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> dict[str, str]:
    db_test = get_owned_speed_test(test_id, db, user)
    db.query(models.Athlete).filter(
        models.Athlete.preferred_speed_test_id == test_id
    ).update(
        {models.Athlete.preferred_speed_test_id: None},
        synchronize_session=False,
    )
    db.delete(db_test)
    db.commit()
    return {"detail": "SpeedTest deleted"}


# ─── RSA-IFF Endpoints ──────────────────────────────────────────


def get_rsa_sprint_times(db: Session, test_id: int) -> list[float]:
    rows = (
        db.query(models.RsaSprintTime)
        .filter(models.RsaSprintTime.rsa_fatigue_test_id == test_id)
        .order_by(models.RsaSprintTime.sprint_order.asc())
        .all()
    )
    return [row.tiempo_s for row in rows]


def build_rsa_fatigue_test_response(db: Session, test: models.RsaFatigueTest) -> dict:
    tiempo_medio = (
        round(test.tiempo_total / test.cantidad_sprints, 2)
        if test.cantidad_sprints > 0
        else 0.0
    )

    velocidad_mejor_kmh = None
    velocidad_peor_kmh = None
    velocidad_media_kmh = None
    if test.distancia_sprint_m is not None:
        speeds = rsa_calculator.calculate_rsa_speeds_kmh(
            test.distancia_sprint_m,
            test.mejor_tiempo,
            test.peor_tiempo,
            tiempo_medio,
        )
        velocidad_mejor_kmh = speeds["velocidad_mejor_kmh"]
        velocidad_peor_kmh = speeds["velocidad_peor_kmh"]
        velocidad_media_kmh = speeds["velocidad_media_kmh"]

    return {
        "id": test.id,
        "athlete_id": test.athlete_id,
        "date": test.date,
        "tiempos": get_rsa_sprint_times(db, test.id),
        "distancia_sprint_m": test.distancia_sprint_m,
        "pausa_s": test.pausa_s,
        "notes": test.notes,
        "cantidad_sprints": test.cantidad_sprints,
        "mejor_tiempo": test.mejor_tiempo,
        "peor_tiempo": test.peor_tiempo,
        "tiempo_total": test.tiempo_total,
        "tiempo_medio": tiempo_medio,
        "tiempo_ideal": test.tiempo_ideal,
        "indice_fatiga_pct": test.indice_fatiga_pct,
        "categoria": test.categoria,
        "velocidad_mejor_kmh": velocidad_mejor_kmh,
        "velocidad_peor_kmh": velocidad_peor_kmh,
        "velocidad_media_kmh": velocidad_media_kmh,
    }


@app.post("/rsa-fatigue-tests", response_model=schemas.RsaFatigueTestResponse)
def create_rsa_fatigue_test(
    data: schemas.RsaFatigueTestInput,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> dict:
    """Create an RSA-IFF test from a list of sprint times."""
    athlete = db.query(models.Athlete).filter(models.Athlete.id == data.athlete_id).first()
    access.assert_can_access_athlete(user, athlete)

    try:
        results = rsa_calculator.calculate_rsa_fatigue_index(data.tiempos)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    db_rsa_test = models.RsaFatigueTest(
        athlete_id=data.athlete_id,
        date=data.date,
        distancia_sprint_m=data.distancia_sprint_m,
        pausa_s=data.pausa_s,
        notes=data.notes,
        cantidad_sprints=results["cantidad_sprints"],
        mejor_tiempo=results["mejor_tiempo"],
        peor_tiempo=results["peor_tiempo"],
        tiempo_total=results["tiempo_total"],
        tiempo_ideal=results["tiempo_ideal"],
        indice_fatiga_pct=results["indice_fatiga_pct"],
        categoria=results["categoria"],
    )
    db.add(db_rsa_test)
    db.flush()

    for order, tiempo in enumerate(data.tiempos):
        db.add(
            models.RsaSprintTime(
                rsa_fatigue_test_id=db_rsa_test.id,
                sprint_order=order,
                tiempo_s=tiempo,
            )
        )

    db.commit()
    db.refresh(db_rsa_test)

    return build_rsa_fatigue_test_response(db, db_rsa_test)


@app.get("/rsa-fatigue-tests/{test_id}", response_model=schemas.RsaFatigueTestResponse)
def get_rsa_fatigue_test(
    test_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> dict:
    test = get_owned_rsa_fatigue_test(test_id, db, user)
    return build_rsa_fatigue_test_response(db, test)


@app.get("/athletes/{athlete_id}/rsa-fatigue-tests", response_model=list[schemas.RsaFatigueTestSummary])
def list_rsa_fatigue_tests(
    athlete_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> list[dict]:
    """List all RSA-IFF tests for an athlete, newest first."""
    athlete = db.query(models.Athlete).filter(models.Athlete.id == athlete_id).first()
    access.assert_can_access_athlete(user, athlete)

    tests = (
        db.query(models.RsaFatigueTest)
        .filter(models.RsaFatigueTest.athlete_id == athlete_id)
        .order_by(models.RsaFatigueTest.date.desc())
        .all()
    )

    return [
        {
            "id": test.id,
            "athlete_id": test.athlete_id,
            "date": test.date,
            "distancia_sprint_m": test.distancia_sprint_m,
            "pausa_s": test.pausa_s,
            "cantidad_sprints": test.cantidad_sprints,
            "tiempos": get_rsa_sprint_times(db, test.id),
            "mejor_tiempo": test.mejor_tiempo,
            "peor_tiempo": test.peor_tiempo,
            "tiempo_total": test.tiempo_total,
            "tiempo_ideal": test.tiempo_ideal,
            "indice_fatiga_pct": test.indice_fatiga_pct,
            "categoria": test.categoria,
        }
        for test in tests
    ]


@app.delete("/rsa-fatigue-tests/{test_id}")
def delete_rsa_fatigue_test(
    test_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.require_full_session),
) -> dict[str, str]:
    db_test = get_owned_rsa_fatigue_test(test_id, db, user)
    db.query(models.RsaSprintTime).filter(
        models.RsaSprintTime.rsa_fatigue_test_id == test_id
    ).delete(synchronize_session=False)
    db.delete(db_test)
    db.commit()
    return {"detail": "RsaFatigueTest deleted"}
