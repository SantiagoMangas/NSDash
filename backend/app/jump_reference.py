"""Referencias de CMJ (media y SD). Los cortes z se calculan, no se guardan."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

# (id, nombre, sexo, media cm, sd cm)
_GROUPS: tuple[tuple[str, str, str, float, float], ...] = (
    ("f_basket_ncaa_d1_mas_minutos", "Básquet NCAA D1 (más minutos jugados)", "F", 34.1, 4.4),
    ("f_basket_ncaa_d1_menos_minutos", "Básquet NCAA D1 (menos minutos jugados)", "F", 28.1, 4.0),
    ("f_volley_ncaa_d1", "Vóley NCAA D1", "F", 36.2, 3.9),
    ("f_volley_europa", "Vóley Europa", "F", 29.4, 4.2),
    ("f_velocistas_100_400", "Velocistas 100 a 400 m", "F", 31.7, 3.5),
    ("f_futbol_ncaa_d1", "Fútbol NCAA D1", "F", 28.9, 4.2),
    ("f_hockey_sub19", "Hockey Césped Sub-19", "F", 32.3, 4.5),
    ("m_basket_ncaa_d1_mas_minutos", "Básquet NCAA D1 (más minutos)", "M", 53.4, 6.6),
    ("m_basket_ncaa_d1_menos_minutos", "Básquet NCAA D1 (menos minutos)", "M", 48.8, 6.6),
    ("m_basket_acb", "Básquet ACB 1.ª división", "M", 39.2, 1.9),
    ("m_basket_leb_oro", "Básquet LEB Oro 2.ª división", "M", 36.0, 2.0),
    ("m_velocistas_100_400", "Velocistas 100 a 400 m", "M", 43.5, 5.9),
    ("m_voleibol_profesional", "Voleibol profesional", "M", 37.9, 5.7),
    ("m_rugby_profesional", "Rugby profesional", "M", 36.4, 4.5),
    ("m_futbol_premier", "Fútbol Premier League", "M", 36.3, 5.4),
    ("m_hockey_sub19", "Hockey Césped Sub-19", "M", 38.3, 4.7),
)

Z_CUTS = (-3, -2, -1, 0, 1, 2, 3)
Z_CHART_MIN = -4.0
Z_CHART_MAX = 4.0


def _as_group(row: tuple[str, str, str, float, float]) -> dict:
    group_id, name, sex, media, sd = row
    return {"id": group_id, "name": name, "sex": sex, "media": media, "sd": sd}


def list_group_rows() -> list[dict]:
    return [_as_group(row) for row in _GROUPS]


def get_group(group_id: str) -> Optional[dict]:
    for row in _GROUPS:
        if row[0] == group_id:
            return _as_group(row)
    return None


def cut_cm(media: float, sd: float, z: int) -> float:
    """media + z * SD, redondeado a 1 decimal."""
    value = Decimal(str(media)) + Decimal(z) * Decimal(str(sd))
    return float(value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def cuts_for(media: float, sd: float) -> list[dict]:
    return [{"z": z, "cm": cut_cm(media, sd, z)} for z in Z_CUTS]


def performance_level(z: float) -> str:
    if z >= 3:
        return "Outlier (valor atípico grande)"
    if z >= 1:
        return "Óptimo (sobre la media)"
    if z > -1:
        return "Media (competitivo)"
    if z > -3:
        return "Bajo (debajo de la media)"
    return "Deficiente (valor preocupante)"


def score_cmj(cmj_cm: float, media: float, sd: float) -> Optional[dict]:
    """z real y z acotado a [-4, +4] para el gráfico. None si SD es 0."""
    if sd == 0:
        return None
    z_raw = (Decimal(str(cmj_cm)) - Decimal(str(media))) / Decimal(str(sd))
    z_real = float(z_raw.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))
    clamped = min(Decimal(str(Z_CHART_MAX)), max(Decimal(str(Z_CHART_MIN)), z_raw))
    z_grafico = float(clamped.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))
    return {
        "cmj": cmj_cm,
        "media": media,
        "sd": sd,
        "z": z_real,
        "z_grafico": z_grafico,
        "nivel": performance_level(float(z_raw)),
        "diferencia_cm": float(
            (Decimal(str(cmj_cm)) - Decimal(str(media))).quantize(
                Decimal("0.0001"), rounding=ROUND_HALF_UP
            )
        ),
        "cortes": cuts_for(media, sd),
    }


def reference_catalog(sex: Optional[str] = None) -> list[dict]:
    sex_filter = sex.strip().upper() if sex else None
    catalog = []
    for group in list_group_rows():
        if sex_filter is not None and group["sex"] != sex_filter:
            continue
        catalog.append({**group, "cortes": cuts_for(group["media"], group["sd"])})
    return catalog
