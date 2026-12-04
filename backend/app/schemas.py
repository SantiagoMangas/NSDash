import math
from datetime import date as Date, datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator


class LoginRequest(BaseModel):
    email: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str


class UserResponse(BaseModel):
    id: int
    email: str


class UserMeResponse(BaseModel):
    id: int
    email: str
    role: str
    name: Optional[str] = None
    photo_url: Optional[str] = None
    bio: Optional[str] = None
    phone: Optional[str] = None
    must_change_password: bool = False


class UserProfileUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=255)
    photo_url: Optional[str] = Field(default=None, max_length=2048)
    bio: Optional[str] = Field(default=None, max_length=2000)
    phone: Optional[str] = Field(default=None, max_length=50)


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


class CoachCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    email: str
    password: str = Field(min_length=8)
    bio: Optional[str] = Field(default=None, max_length=2000)


class CoachSummary(BaseModel):
    id: int
    email: str
    name: Optional[str] = None
    bio: Optional[str] = None
    phone: Optional[str] = None
    photo_url: Optional[str] = None
    is_active: bool
    must_change_password: bool
    athlete_count: int = 0


class CoachCreateResponse(CoachSummary):
    """Incluye la contraseña temporal una sola vez en la respuesta HTTP."""

    temporary_password: str


class CoachAdminUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    email: Optional[str] = None
    photo_url: Optional[str] = Field(default=None, max_length=2048)
    bio: Optional[str] = Field(default=None, max_length=2000)
    phone: Optional[str] = Field(default=None, max_length=50)
    is_active: Optional[bool] = None


class CoachResetPasswordResponse(BaseModel):
    temporary_password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    must_change_password: bool = False
    role: str


class AthleteCreate(BaseModel):
    name: str
    team_id: Optional[int] = None
    sport: Optional[str] = Field(default=None, max_length=100)
    sport_id: Optional[int] = None
    position_id: Optional[int] = None
    height_cm: Optional[float] = None
    body_weight_kg: Optional[float] = None
    goal: Optional[str] = Field(default=None, max_length=500)
    notes: Optional[str] = None
    birth_date: Optional[Date] = None
    injuries: Optional[str] = None
    email: str = Field(..., max_length=255)
    phone: Optional[str] = Field(default=None, max_length=50)
    photo_url: Optional[str] = Field(default=None, max_length=2048)
    sex: Optional[str] = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("El nombre no puede estar vacío")
        return stripped

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("El email es obligatorio")
        if "@" not in stripped or stripped.startswith("@") or stripped.endswith("@"):
            raise ValueError("Ingresá un email válido")
        return stripped

    @field_validator("height_cm")
    @classmethod
    def validate_height_cm(cls, value: Optional[float]) -> Optional[float]:
        if value is None:
            return value
        if not math.isfinite(value) or value <= 0:
            raise ValueError("La altura debe ser un número mayor a 0")
        if value < 100 or value > 250:
            raise ValueError("La altura debe estar entre 100 y 250 cm")
        return value

    @field_validator("body_weight_kg")
    @classmethod
    def validate_body_weight_kg(cls, value: Optional[float]) -> Optional[float]:
        if value is None:
            return value
        if not math.isfinite(value) or value <= 0:
            raise ValueError("El peso corporal debe ser un número mayor a 0")
        if value < 30 or value > 300:
            raise ValueError("El peso corporal debe estar entre 30 y 300 kg")
        return value

    @field_validator("sex")
    @classmethod
    def validate_sex(cls, value: Optional[str]) -> Optional[str]:
        return _validate_athlete_sex(value)


class AthleteUpdate(BaseModel):
    name: Optional[str] = None
    team_id: Optional[int] = None
    sport: Optional[str] = Field(default=None, max_length=100)
    sport_id: Optional[int] = None
    position_id: Optional[int] = None
    height_cm: Optional[float] = None
    body_weight_kg: Optional[float] = None
    goal: Optional[str] = Field(default=None, max_length=500)
    notes: Optional[str] = None
    birth_date: Optional[Date] = None
    injuries: Optional[str] = None
    email: Optional[str] = Field(default=None, max_length=255)
    phone: Optional[str] = Field(default=None, max_length=50)
    photo_url: Optional[str] = Field(default=None, max_length=2048)
    sex: Optional[str] = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        stripped = value.strip()
        if not stripped:
            raise ValueError("El nombre no puede estar vacío")
        return stripped

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        stripped = value.strip()
        if not stripped:
            raise ValueError("El email no puede estar vacío")
        if "@" not in stripped or stripped.startswith("@") or stripped.endswith("@"):
            raise ValueError("Ingresá un email válido")
        return stripped

    @field_validator("height_cm")
    @classmethod
    def validate_height_cm(cls, value: Optional[float]) -> Optional[float]:
        if value is None:
            return value
        if not math.isfinite(value) or value <= 0:
            raise ValueError("La altura debe ser un número mayor a 0")
        if value < 100 or value > 250:
            raise ValueError("La altura debe estar entre 100 y 250 cm")
        return value

    @field_validator("body_weight_kg")
    @classmethod
    def validate_body_weight_kg(cls, value: Optional[float]) -> Optional[float]:
        if value is None:
            return value
        if not math.isfinite(value) or value <= 0:
            raise ValueError("El peso corporal debe ser un número mayor a 0")
        if value < 30 or value > 300:
            raise ValueError("El peso corporal debe estar entre 30 y 300 kg")
        return value

    @field_validator("sex")
    @classmethod
    def validate_sex(cls, value: Optional[str]) -> Optional[str]:
        return _validate_athlete_sex(value)


class AthleteResponse(BaseModel):
    id: int
    name: str
    coach_id: int
    team_id: Optional[int] = None
    sport: Optional[str] = None
    sport_id: Optional[int] = None
    position_id: Optional[int] = None
    position_name: Optional[str] = None
    height_cm: Optional[float] = None
    body_weight_kg: Optional[float] = None
    goal: Optional[str] = None
    notes: Optional[str] = None
    birth_date: Optional[Date] = None
    age: Optional[int] = None
    injuries: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    photo_url: Optional[str] = None
    sex: Optional[str] = None


def _validate_athlete_sex(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    stripped = value.strip().upper()
    if stripped not in {"F", "M"}:
        raise ValueError('El sexo debe ser "F" o "M"')
    return stripped


JUMP_HEIGHT_CM_MAX = 150.0
JUMP_BOX_CM_MAX = 150.0
JUMP_CONTACT_MS_MIN = 20.0
JUMP_CONTACT_MS_MAX = 2000.0


class JumpLogCreate(BaseModel):
    date: Date
    jump_type: str
    height_cm: float
    box_height_cm: Optional[float] = None
    contact_time_ms: Optional[float] = None

    @field_validator("jump_type")
    @classmethod
    def validate_jump_type(cls, value: str) -> str:
        normalized = value.strip().upper()
        if normalized not in {"SJ", "CMJ", "ABK", "DJ"}:
            raise ValueError("jump_type debe ser SJ, CMJ, ABK o DJ")
        return normalized

    @field_validator("height_cm")
    @classmethod
    def validate_height_cm(cls, value: float) -> float:
        if not math.isfinite(value) or value <= 0:
            raise ValueError("La altura debe ser mayor a 0")
        if value > JUMP_HEIGHT_CM_MAX:
            raise ValueError(f"La altura no puede superar {JUMP_HEIGHT_CM_MAX:g} cm")
        return value

    @field_validator("box_height_cm")
    @classmethod
    def validate_box_height_cm(cls, value: Optional[float]) -> Optional[float]:
        if value is None:
            return None
        if not math.isfinite(value) or value <= 0:
            raise ValueError("La altura del cajón debe ser mayor a 0")
        if value > JUMP_BOX_CM_MAX:
            raise ValueError(f"La altura del cajón no puede superar {JUMP_BOX_CM_MAX:g} cm")
        return value

    @field_validator("contact_time_ms")
    @classmethod
    def validate_contact_time_ms(cls, value: Optional[float]) -> Optional[float]:
        if value is None:
            return None
        if not math.isfinite(value) or value <= 0:
            raise ValueError("El tiempo de contacto debe ser mayor a 0")
        if value < JUMP_CONTACT_MS_MIN or value > JUMP_CONTACT_MS_MAX:
            raise ValueError(
                f"El tiempo de contacto debe estar entre {JUMP_CONTACT_MS_MIN:g} y {JUMP_CONTACT_MS_MAX:g} ms"
            )
        return value

    @model_validator(mode="after")
    def validate_type_fields(self) -> "JumpLogCreate":
        dj_fields = (self.box_height_cm, self.contact_time_ms)
        if self.jump_type == "DJ":
            if self.box_height_cm is None or self.contact_time_ms is None:
                raise ValueError("DJ requiere height_cm, box_height_cm y contact_time_ms")
        elif any(field is not None for field in dj_fields):
            raise ValueError("SJ, CMJ y ABK no admiten box_height_cm ni contact_time_ms")
        return self


class JumpLogResponse(BaseModel):
    id: int
    athlete_id: int
    date: Date
    jump_type: str
    height_cm: float
    box_height_cm: Optional[float] = None
    contact_time_ms: Optional[float] = None
    created_at: datetime


class TeamCreate(BaseModel):
    name: str
    image_url: Optional[str] = Field(default=None, max_length=2048)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("El nombre no puede estar vacío")
        return stripped


class TeamUpdate(BaseModel):
    name: Optional[str] = None
    image_url: Optional[str] = Field(default=None, max_length=2048)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        stripped = value.strip()
        if not stripped:
            raise ValueError("El nombre no puede estar vacío")
        return stripped


class TeamResponse(BaseModel):
    id: int
    coach_id: int
    name: str
    image_url: Optional[str] = None


class SportCreate(BaseModel):
    name: str

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("El nombre no puede estar vacío")
        return stripped


class SportUpdate(BaseModel):
    name: Optional[str] = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        stripped = value.strip()
        if not stripped:
            raise ValueError("El nombre no puede estar vacío")
        return stripped


class SportResponse(BaseModel):
    id: int
    name: str


class PositionCreate(BaseModel):
    sport_id: int
    name: str

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("El nombre no puede estar vacío")
        return stripped


class PositionUpdate(BaseModel):
    name: Optional[str] = None
    sport_id: Optional[int] = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        stripped = value.strip()
        if not stripped:
            raise ValueError("El nombre no puede estar vacío")
        return stripped


class PositionResponse(BaseModel):
    id: int
    sport_id: int
    name: str


class ExerciseResponse(BaseModel):
    id: int
    name: str
    formula_type: str
    rm_coefficient: Optional[float] = None
    percentage_curve: str
    log_kind: str = "rm_estimated"

    model_config = {"from_attributes": True}


class ExerciseCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    formula_type: str
    rm_coefficient: Optional[float] = None
    percentage_curve: str

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("El nombre no puede estar vacío.")
        return stripped

    @field_validator("formula_type")
    @classmethod
    def normalize_formula_type(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized != "brzycki":
            raise ValueError("formula_type debe ser brzycki.")
        return normalized

    @field_validator("percentage_curve")
    @classmethod
    def normalize_percentage_curve(cls, value: str) -> str:
        normalized = value.strip().lower()
        allowed = {
            "sentadilla",
            "peso_muerto",
            "banco_plano",
        }
        if normalized not in allowed:
            raise ValueError("percentage_curve no válida.")
        return normalized

    @field_validator("rm_coefficient")
    @classmethod
    def validate_rm_coefficient(cls, value: Optional[float]) -> Optional[float]:
        if value is None:
            return None
        raise ValueError("Brzycki no usa rm_coefficient; omití el campo.")


class TrainingLogCreate(BaseModel):
    athlete_id: int
    exercise_id: int
    date: Date
    weight: float
    reps: int
    pull_up_modality: Optional[str] = None

    @field_validator("reps")
    @classmethod
    def validate_reps_create(cls, value: int) -> int:
        if not isinstance(value, int) or value <= 0:
            raise ValueError("Las repeticiones deben ser un número entero mayor a 0")
        if value > 30:
            raise ValueError(
                "Las repeticiones no pueden superar 30 para estimar RM con la fórmula de Brzycki."
            )
        return value


class TrainingLogUpdate(BaseModel):
    date: Optional[Date] = None
    weight: Optional[float] = None
    reps: Optional[int] = None
    pull_up_modality: Optional[str] = None

    @field_validator("weight")
    @classmethod
    def validate_weight(cls, value: Optional[float]) -> Optional[float]:
        if value is None:
            return value
        if not math.isfinite(value) or value < 0:
            raise ValueError("El peso debe ser un número mayor o igual a 0")
        return value

    @field_validator("reps")
    @classmethod
    def validate_reps(cls, value: Optional[int]) -> Optional[int]:
        if value is None:
            return value
        if not isinstance(value, int) or value <= 0:
            raise ValueError("Las repeticiones deben ser un número entero mayor a 0")
        if value > 30:
            raise ValueError(
                "Las repeticiones no pueden superar 30 para estimar RM con la fórmula de Brzycki."
            )
        return value


class TrainingLogResponse(BaseModel):
    id: int
    athlete_id: int
    exercise_id: int
    date: Date
    weight: float
    reps: int
    estimated_rm: Optional[float]
    pull_up_modality: Optional[str] = None


class SprintLogCreate(BaseModel):
    athlete_id: int
    distance: float
    time_seconds: float
    date: Date
    notes: Optional[str] = None

    @field_validator("distance", "time_seconds")
    @classmethod
    def validate_positive_finite(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("El valor debe ser un número válido")
        if value <= 0:
            raise ValueError("El valor debe ser mayor a 0")
        return value


class SprintLogResponse(BaseModel):
    id: int
    athlete_id: int
    distance: float
    time_seconds: float
    date: Date
    notes: Optional[str]
    average_speed: float


class SprintLogDetail(BaseModel):
    id: int
    athlete_id: int
    distance: float
    time_seconds: float
    date: Date
    notes: Optional[str]
    average_speed: float
    pr_time: Optional[float]
    fatigue_percent: Optional[float]


# ─── VAM Schemas ──────────────────────────────────────────────


class VamTestInput(BaseModel):
    athlete_id: int
    date: Date
    test_type: str  # "vam_2000m" | "vam_5min" | "test_30_15_ift" | "yoyo_ri1"
    value1: float   # distancia o velocidad según test_type
    value2: Optional[float] = None  # tiempo o nivel según test_type
    notes: Optional[str] = None

    @field_validator("test_type")
    @classmethod
    def validate_test_type(cls, v):
        allowed = {"vam_2000m", "vam_5min", "test_30_15_ift", "yoyo_ri1"}
        if v not in allowed:
            raise ValueError(f"test_type debe ser uno de: {allowed}")
        return v

    @field_validator("value1")
    @classmethod
    def validate_value1(cls, v):
        if not math.isfinite(v) or v <= 0:
            raise ValueError("value1 debe ser un número positivo válido")
        return v

    @field_validator("value2")
    @classmethod
    def validate_value2(cls, v):
        if v is not None and (not math.isfinite(v) or v <= 0):
            raise ValueError("value2 debe ser un número positivo válido")
        return v


class VamZoneResponse(BaseModel):
    zona: str
    intensidad: str
    pct_min: float
    pct_max: float
    velocidad_ms: float
    velocidad_kmh: float
    vel_min_kmh: float
    vel_max_kmh: float
    ritmo_min_seg: float   # ritmo mínimo en segundos por km
    ritmo_max_seg: float


class SprintTimeResponse(BaseModel):
    distancia: float
    tiempo_segundos: float


class VamTestResponse(BaseModel):
    id: int
    athlete_id: int
    date: Date
    test_type: str
    vam_mpm: float
    vam_kmh: float
    vam_ms: float
    ritmo_str: str
    notes: Optional[str]
    zonas: list[VamZoneResponse]
    tiempos_sprint: list[SprintTimeResponse]


class VamTestSummary(BaseModel):
    id: int
    athlete_id: int
    date: Date
    test_type: str
    vam_kmh: float
    ritmo_str: str


class YoyoLevelItem(BaseModel):
    nivel: int
    velocidad_kmh: float


class VamTestSummaryItem(BaseModel):
    test_type: str
    date: Date
    vam_kmh: float


class BestVamTest(BaseModel):
    test_type: str
    date: Date
    vam_kmh: float
    vam_mpm: float
    vam_ms: float
    vam_mpm_formatted: str


class VelocityZoneResponse(BaseModel):
    zona: str
    intensidad: str
    pct_min: float
    pct_max: float
    velocidad_ms: float
    velocidad_kmh: float
    vel_min_kmh: float
    vel_max_kmh: float
    ritmo_min: str
    ritmo_max: str


class ZonesSource(BaseModel):
    available: bool
    test_type: Optional[str] = None
    vam_kmh: Optional[float] = None


class IntervalRow(BaseModel):
    porcentaje: int
    velocidad_kmh: float
    ritmo_str: str
    tipo: str


class IntervalTable(BaseModel):
    source: str
    reference_kmh: float
    rows: list[IntervalRow]


class IntervalTables(BaseModel):
    from_vam: Optional[IntervalTable] = None
    from_30_15: Optional[IntervalTable] = None
    from_yoyo: Optional[IntervalTable] = None
    from_speed_test: Optional[IntervalTable] = None


class UnitConversions(BaseModel):
    vam_kmh: float
    vam_mpm: float
    vam_ms: float
    vam_mpm_formatted: str


# ─── Speed Test (MSS) Schemas ───────────────────────────────────


class SpeedTestInput(BaseModel):
    athlete_id: int
    date: Date
    distancia_m: float
    tiempo_s: float
    velocidad_pico_kmh: Optional[float] = None
    notes: Optional[str] = None

    @field_validator("distancia_m")
    @classmethod
    def validate_distancia_m(cls, v: float) -> float:
        if not math.isfinite(v) or v <= 0:
            raise ValueError("distancia_m debe ser un número positivo válido")
        return v

    @field_validator("tiempo_s")
    @classmethod
    def validate_tiempo_s(cls, v: float) -> float:
        if not math.isfinite(v) or v <= 0:
            raise ValueError("tiempo_s debe ser un número positivo válido")
        return v

    @field_validator("velocidad_pico_kmh")
    @classmethod
    def validate_velocidad_pico_kmh(cls, v: Optional[float]) -> Optional[float]:
        if v is None:
            return None
        if not math.isfinite(v) or v <= 0:
            raise ValueError("velocidad_pico_kmh debe ser un número positivo válido")
        return v


class SpeedTestResponse(BaseModel):
    id: int
    athlete_id: int
    date: Date
    distancia_m: float
    tiempo_s: float
    vel_kmh: float
    velocidad_pico_kmh: Optional[float] = None
    mss_kmh: float
    ritmo_str: str
    notes: Optional[str]


class SpeedTestSummary(BaseModel):
    id: int
    athlete_id: int
    date: Date
    distancia_m: float
    tiempo_s: float
    vel_kmh: float
    velocidad_pico_kmh: Optional[float] = None
    mss_kmh: float
    ritmo_str: str


# ─── RSA-IFF Schemas ────────────────────────────────────────────


class RsaFatigueTestInput(BaseModel):
    athlete_id: int
    date: Date
    tiempos: list[float]
    distancia_sprint_m: Optional[float] = None
    pausa_s: Optional[float] = None
    notes: Optional[str] = None

    @field_validator("tiempos")
    @classmethod
    def validate_tiempos(cls, v: list[float]) -> list[float]:
        if len(v) < 2:
            raise ValueError("tiempos debe contener al menos 2 sprints para calcular el índice de fatiga")
        for tiempo in v:
            if not math.isfinite(tiempo) or tiempo <= 0:
                raise ValueError("cada tiempo debe ser un número positivo válido")
        return v

    @field_validator("distancia_sprint_m")
    @classmethod
    def validate_distancia_sprint_m(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and (not math.isfinite(v) or v <= 0):
            raise ValueError("distancia_sprint_m debe ser un número positivo válido")
        return v

    @field_validator("pausa_s")
    @classmethod
    def validate_pausa_s(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and (not math.isfinite(v) or v <= 0):
            raise ValueError("pausa_s debe ser un número positivo válido")
        return v


class RsaFatigueTestResponse(BaseModel):
    id: int
    athlete_id: int
    date: Date
    tiempos: list[float]
    distancia_sprint_m: Optional[float]
    pausa_s: Optional[float]
    notes: Optional[str]
    cantidad_sprints: int
    mejor_tiempo: float
    peor_tiempo: float
    tiempo_total: float
    tiempo_medio: float
    tiempo_ideal: float
    indice_fatiga_pct: float
    categoria: str
    velocidad_mejor_kmh: Optional[float] = None
    velocidad_peor_kmh: Optional[float] = None
    velocidad_media_kmh: Optional[float] = None


class RsaFatigueTestSummary(BaseModel):
    id: int
    athlete_id: int
    date: Date
    distancia_sprint_m: Optional[float] = None
    pausa_s: Optional[float] = None
    cantidad_sprints: int
    tiempos: list[float] = []
    mejor_tiempo: float = 0.0
    peor_tiempo: float = 0.0
    tiempo_total: float = 0.0
    tiempo_ideal: float = 0.0
    indice_fatiga_pct: float
    categoria: str


# ─── ASR (Anaerobic Speed Reserve) Schemas ───────────────────────


class AsrComparativaPorMss(BaseModel):
    pct_mss: float
    velocidad_kmh: float
    srr_pct: float


class AsrComparativaPorSrr(BaseModel):
    pct_srr: float
    velocidad_kmh: float
    mmss_pct: float


class AsrResponse(BaseModel):
    athlete_id: int
    missing: list[str] = []
    mss_kmh: Optional[float] = None
    ift_kmh: Optional[float] = None
    asr_kmh: Optional[float] = None
    comparativa_por_mss: Optional[AsrComparativaPorMss] = None
    comparativa_por_srr: Optional[AsrComparativaPorSrr] = None


# ─── National table / team grouping ──────────────────────────────


class NationalTableAthleteRow(BaseModel):
    athlete_id: int
    nombre: str
    missing: list[str] = []
    ift_kmh: Optional[float] = None
    mmss_kmh: Optional[float] = None
    asr_kmh: Optional[float] = None
    velocidad_referencia_kmh: Optional[float] = None
    pct_srr: Optional[float] = None


class NationalTableResponse(BaseModel):
    pct_srr: float
    athletes: list[NationalTableAthleteRow]


class NationalGroupAthlete(BaseModel):
    athlete_id: int
    nombre: str
    velocidad_referencia_kmh: float


class NationalGroup(BaseModel):
    grupo: int
    techo_kmh: float
    athletes: list[NationalGroupAthlete]


class NationalTableGroupsResponse(BaseModel):
    pct_srr: float
    cantidad_grupos: int
    diferencia_pct: float
    athletes: list[NationalTableAthleteRow]
    groups: list[NationalGroup]
    sin_datos: list[NationalTableAthleteRow]


class UnitConversionRequest(BaseModel):
    value: float
    from_unit: str

    @field_validator("from_unit")
    @classmethod
    def validate_from_unit(cls, v: str) -> str:
        allowed = {"kmh", "mpm", "ms"}
        if v not in allowed:
            raise ValueError(f"from_unit debe ser uno de: {allowed}")
        return v


class UnitConversionResponse(BaseModel):
    kmh: float
    mpm: float
    mpm_str: str
    ms: float


class HiitCortoIntensityResult(BaseModel):
    velocidad_kmh: float
    ritmo_str: str
    trabajo_s: float
    trabajo_str: str
    pausa_s: float
    pausa_str: str


class HiitCortoCalculateRequest(BaseModel):
    reference_kmh: float
    intensidad_pct_min: float
    intensidad_pct_max: float
    distancia_m: float
    reps: int
    series: int
    macro_pausa_min: float
    ratio: str


class HiitCortoCalculateResponse(BaseModel):
    min: HiitCortoIntensityResult
    max: HiitCortoIntensityResult
    volumen_m: int
    densidad_min: float


class HiitLargoIntensityResult(BaseModel):
    velocidad_kmh: float
    ritmo_str: str
    trabajo_s: float
    trabajo_str: str
    pausa_s: float
    pausa_str: str


class HiitLargoCalculateRequest(BaseModel):
    reference_kmh: float
    intensidad_pct_min: float
    intensidad_pct_max: float
    distancia_m: float
    reps: int
    series: int
    macro_pausa_min: float
    ratio: str


class HiitLargoCalculateResponse(BaseModel):
    min: HiitLargoIntensityResult
    max: HiitLargoIntensityResult
    volumen_m: int
    densidad_min: float


class HiitContinuoIntensityResult(BaseModel):
    velocidad_kmh: float
    ritmo_str: str
    distancia_m: float
    trabajo_s: float
    trabajo_str: str
    pausa_s: float
    pausa_str: str


class HiitContinuoLargoCalculateRequest(BaseModel):
    reference_kmh: float
    intensidad_pct_min: float
    intensidad_pct_max: float
    trabajo_min: float
    serie_min: float
    bloques: int
    macro_pausa_min: float
    ratio: str


class HiitContinuoCortoCalculateRequest(BaseModel):
    reference_kmh: float
    intensidad_pct_min: float
    intensidad_pct_max: float
    trabajo_s: float
    serie_min: float
    bloques: int
    macro_pausa_min: float
    ratio: str


class HiitContinuoCalculateResponse(BaseModel):
    entrenamiento: str
    min: HiitContinuoIntensityResult
    max: HiitContinuoIntensityResult
    serie_min: float
    densidad_min: float
    densidad_str: str
    volumen_serie_m: float
    volumen_trabajo_m: float
    z2_kmh: float
    z2_ritmo_str: str
    z2_pct_min: float
    z2_pct_max: float


class MasTrainingIntensityResult(BaseModel):
    velocidad_kmh: float
    ritmo_str: str
    distancia_m: float
    trabajo_s: float
    trabajo_str: str
    pausa_s: float
    pausa_str: str
    volumen_serie_m: float
    volumen_trabajo_m: float


class MasTrainingCalculateRequest(BaseModel):
    reference_kmh: float
    intensidad_pct_min: float
    intensidad_pct_max: float
    trabajo_s: float
    serie_min: float
    bloques: int
    macro_pausa_min: float
    ratio: str
    entrenamiento: str
    cod: str
    shuttles: float = 0
    fecha: Optional[Date] = None


class MasTrainingCalculateResponse(BaseModel):
    metodologia: str
    entrenamiento: str
    fecha: Optional[Date] = None
    cod: str
    shuttles: float
    ciclos: float
    min: MasTrainingIntensityResult
    max: MasTrainingIntensityResult
    serie_min: float
    densidad_min: float
    densidad_str: str


class TempoRunIntensityResult(BaseModel):
    velocidad_kmh: float
    ritmo_str: str
    trabajo_s: float
    trabajo_str: str
    pausa_s: float
    pausa_str: str


class TempoRunCalculateRequest(BaseModel):
    reference_kmh: float
    intensidad_pct_min: float
    intensidad_pct_max: float
    distancia_m: float
    pausa_m: float
    series: int
    bloques: int
    ratio: str
    entrenamiento: str
    cod: str
    shuttles: float = 0
    fecha: Optional[Date] = None


class TempoRunCalculateResponse(BaseModel):
    metodologia: str
    entrenamiento: str
    fecha: Optional[Date] = None
    cod: str
    shuttles: float
    distancia_m: float
    distancia_ajustada_m: float
    pausa_m: float
    series: int
    bloques: int
    min: TempoRunIntensityResult
    max: TempoRunIntensityResult
    volumen_serie_m: float
    volumen_trabajo_m: float


class TempoRunSessionSave(BaseModel):
    athlete_id: int
    payload: TempoRunCalculateRequest


class TempoRunSessionSummary(BaseModel):
    id: int
    athlete_id: int
    date: Date
    entrenamiento: str
    reference_kmh: float
    summary: str


class TrainingSessionHistoryItem(BaseModel):
    """Fila del historial unificado de calculadoras (entrenamientos guardados)."""

    id: int
    athlete_id: int
    date: Date
    calculator: str
    entrenamiento: str
    reference_kmh: float
    summary: str
    source: str
    saved_at: Optional[datetime] = None


class TempoRunSessionDetail(BaseModel):
    id: int
    athlete_id: int
    date: Date
    reference_kmh: float
    snapshot: dict


class SavedTrainingSessionSave(BaseModel):
    athlete_id: int
    source: str
    date: Date
    payload: dict


class SavedTrainingSessionSummary(BaseModel):
    id: int
    athlete_id: int
    date: Date
    calculator: str
    entrenamiento: str
    reference_kmh: float
    summary: str
    source: str


class SavedTrainingSessionDetail(BaseModel):
    id: int
    athlete_id: int
    date: Date
    reference_kmh: float
    source: str
    snapshot: dict


class RsaIntensityResult(BaseModel):
    velocidad_kmh: float
    ritmo_str: str
    trabajo_s: float
    trabajo_str: str
    pausa_s: float
    pausa_str: str


class RsaCalculateRequest(BaseModel):
    reference_kmh: float
    intensidad_pct_min: float
    intensidad_pct_max: float
    distancia_m: float
    reps: int
    series: int
    ratio: str
    entrenamiento: str


class RsaCalculateResponse(BaseModel):
    entrenamiento: str
    min: RsaIntensityResult
    max: RsaIntensityResult
    volumen_serie_m: float
    volumen_trabajo_m: float


class PreferredSpeedTestUpdate(BaseModel):
    speed_test_id: Optional[int] = None


class PreferredSpeedTestResponse(BaseModel):
    athlete_id: int
    preferred_speed_test_id: Optional[int] = None


class VelocityDashboard(BaseModel):
    athlete_id: int
    best_test: BestVamTest
    all_tests_summary: list[VamTestSummaryItem]
    zones_source: ZonesSource
    training_zones: list[VelocityZoneResponse]
    interval_tables: IntervalTables
    sprint_reference: list[SprintTimeResponse]
    unit_conversions: UnitConversions
    # Preferencia persistida (null = automático). Id en uso para Tempo/RST/SIT.
    preferred_speed_test_id: Optional[int] = None
    speed_test_reference_id: Optional[int] = None
