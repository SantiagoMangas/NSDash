"""Índices de salto. Funciones puras: no persisten resultados."""

from __future__ import annotations

import statistics
from typing import Optional

GRAVITY = 9.8

REASON_TEAM_TOO_FEW = "El equipo tiene menos de 2 atletas con CMJ"
REASON_TEAM_ZERO_SD = "El desvío poblacional del equipo es 0"


def _round4(value: float) -> float:
    return round(float(value), 4)


def _empty(missing: list[str], *, with_margin: bool = False) -> dict:
    payload: dict = {"value": None, "category": None, "missing": missing}
    if with_margin:
        payload["low_margin"] = None
    return payload


def elastic_index(sj_cm: Optional[float], cmj_cm: Optional[float]) -> dict:
    """IE = (CMJ - SJ) / SJ * 100."""
    missing: list[str] = []
    if sj_cm is None:
        missing.append("SJ")
    if cmj_cm is None:
        missing.append("CMJ")
    if missing:
        return _empty(missing, with_margin=True)
    if sj_cm == 0:
        return _empty(["SJ"], with_margin=True)

    diff = cmj_cm - sj_cm
    value = diff / sj_cm * 100
    if value > 15:
        category = "excelente uso del CEA"
    elif value >= 5:
        category = "rango normal"
    else:
        category = "déficit de técnica o poca fuerza excéntrica"
    return {
        "value": _round4(value),
        "category": category,
        "missing": [],
        "low_margin": diff < 4,
    }


def coordination_index(cmj_cm: Optional[float], abk_cm: Optional[float]) -> dict:
    """IC = (ABK - CMJ) / ABK * 100."""
    missing: list[str] = []
    if cmj_cm is None:
        missing.append("CMJ")
    if abk_cm is None:
        missing.append("ABK")
    if missing:
        return _empty(missing)
    if abk_cm == 0:
        return _empty(["ABK"])

    value = (abk_cm - cmj_cm) / abk_cm * 100
    if value < 10:
        category = "déficit en el uso del braceo"
    elif value < 12:
        category = "buena contribución"
    else:
        category = "excelente contribución coordinativa"
    return {"value": _round4(value), "category": category, "missing": []}


def reactive_strength_index(
    height_cm: Optional[float], contact_time_ms: Optional[float]
) -> dict:
    """RSI = (h_m) / (contacto_s)."""
    missing: list[str] = []
    if height_cm is None:
        missing.append("height_cm")
    if contact_time_ms is None:
        missing.append("contact_time_ms")
    elif contact_time_ms == 0:
        missing.append("contact_time_ms")
    if missing:
        return _empty(missing)
    contact_s = contact_time_ms / 1000
    if contact_s == 0:
        return _empty(["contact_time_ms"])
    value = (height_cm / 100) / contact_s
    return {"value": _round4(value), "category": None, "missing": []}


def dynamic_reactivity_index(
    height_cm: Optional[float],
    box_height_cm: Optional[float],
    contact_time_ms: Optional[float],
) -> dict:
    """DRI = (h_m + cajón_m) / (9.8 * contacto_s^2)."""
    missing: list[str] = []
    if height_cm is None:
        missing.append("height_cm")
    if box_height_cm is None:
        missing.append("box_height_cm")
    if contact_time_ms is None or contact_time_ms == 0:
        missing.append("contact_time_ms")
    if missing:
        return _empty(missing)
    contact_s = contact_time_ms / 1000
    denominator = GRAVITY * contact_s ** 2
    if denominator == 0:
        return _empty(["contact_time_ms"])
    value = ((height_cm / 100) + (box_height_cm / 100)) / denominator
    return {"value": _round4(value), "category": None, "missing": []}


def _index_value(result: dict) -> Optional[float]:
    if result.get("missing") or result.get("value") is None:
        return None
    return result["value"]


def build_jump_timeline(logs: list[dict]) -> list[dict]:
    """Alturas e índices por fecha, solo con los saltos de ese día."""
    grouped: dict[object, dict[str, dict]] = {}
    ordered = sorted(logs, key=lambda item: (item["date"], item.get("id") or 0))
    for log in ordered:
        grouped.setdefault(log["date"], {})[log["jump_type"]] = log

    rows: list[dict] = []
    for day in sorted(grouped):
        bucket = grouped[day]
        sj = bucket.get("SJ")
        cmj = bucket.get("CMJ")
        abk = bucket.get("ABK")
        dj = bucket.get("DJ")
        sj_h = None if sj is None else sj["height_cm"]
        cmj_h = None if cmj is None else cmj["height_cm"]
        abk_h = None if abk is None else abk["height_cm"]
        dj_h = None if dj is None else dj["height_cm"]
        if dj is None:
            rsi = None
            dri = None
        else:
            rsi = _index_value(reactive_strength_index(dj_h, dj.get("contact_time_ms")))
            dri = _index_value(
                dynamic_reactivity_index(dj_h, dj.get("box_height_cm"), dj.get("contact_time_ms"))
            )
        date_value = day.isoformat() if hasattr(day, "isoformat") else str(day)
        rows.append(
            {
                "date": date_value,
                "sj": sj_h,
                "cmj": cmj_h,
                "abk": abk_h,
                "dj_height": dj_h,
                "ie": _index_value(elastic_index(sj_h, cmj_h)),
                "ic": _index_value(coordination_index(cmj_h, abk_h)),
                "rsi": rsi,
                "dri": dri,
            }
        )
    return rows


def team_cmj_reference(cmj_heights: list[float]) -> dict:
    """Media y desvío poblacional del último CMJ de cada atleta del equipo."""
    if len(cmj_heights) < 2:
        return {"available": False, "reason": REASON_TEAM_TOO_FEW}
    media = statistics.fmean(cmj_heights)
    sd = statistics.pstdev(cmj_heights)
    if sd == 0:
        return {"available": False, "reason": REASON_TEAM_ZERO_SD}
    return {"available": True, "media": media, "sd": sd, "n": len(cmj_heights)}
