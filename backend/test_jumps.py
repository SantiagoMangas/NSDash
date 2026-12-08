"""Cálculos de saltos: índices, cortes z y comparación de equipo."""

import statistics
import uuid
from datetime import date

import pytest
from pydantic import ValidationError

from app.jump_calculators import (
    build_jump_timeline,
    coordination_index,
    dynamic_reactivity_index,
    elastic_index,
    reactive_strength_index,
    team_cmj_reference,
)
from app.jump_reference import cut_cm, get_group, performance_level, score_cmj
from app.schemas import JumpLogCreate


def test_elastic_and_coordination_indices():
    ie = elastic_index(30, 36.6)
    assert ie["value"] == 22.0
    assert ie["category"] == "excelente uso del CEA"
    assert ie["missing"] == []

    ic = coordination_index(36.6, 41)
    assert ic["value"] == 10.7317
    assert ic["category"] == "buena contribución"

    buena = coordination_index(90, 100)
    assert buena["value"] == 10.0
    assert buena["category"] == "buena contribución"

    excelente = coordination_index(88, 100)
    assert excelente["value"] == 12.0
    assert excelente["category"] == "excelente contribución coordinativa"


def test_rsi_dri_and_rejected_payloads():
    rsi = reactive_strength_index(32, 250)
    dri = dynamic_reactivity_index(32, 40, 250)
    assert rsi["value"] == 1.28
    assert dri["value"] == 1.1755

    blocked = elastic_index(0, 36.6)
    assert blocked["value"] is None
    assert blocked["missing"] == ["SJ"]

    with pytest.raises(ValidationError):
        JumpLogCreate(
            date=date(2026, 1, 1),
            jump_type="DJ",
            height_cm=32,
            box_height_cm=40,
        )
    with pytest.raises(ValidationError):
        JumpLogCreate(
            date=date(2026, 1, 1),
            jump_type="SJ",
            height_cm=30,
            box_height_cm=40,
        )

    with pytest.raises(ValidationError):
        JumpLogCreate(date=date(2026, 1, 1), jump_type="SJ", height_cm=200)
    with pytest.raises(ValidationError):
        JumpLogCreate(
            date=date(2026, 1, 1),
            jump_type="DJ",
            height_cm=32,
            box_height_cm=40,
            contact_time_ms=10,
        )


def test_reference_has_sixteen_groups():
    from app.jump_reference import list_group_rows, reference_catalog

    rows = list_group_rows()
    assert len(rows) == 16
    assert len([r for r in rows if r["sex"] == "F"]) == 7
    assert len([r for r in rows if r["sex"] == "M"]) == 9
    assert len(reference_catalog("F")) == 7
    assert len(reference_catalog("M")) == 9


def test_zscore_hockey_sub19():
    female = get_group("f_hockey_sub19")
    male = get_group("m_hockey_sub19")
    assert score_cmj(36.6, female["media"], female["sd"])["z"] == 0.9556
    assert score_cmj(36.6, male["media"], male["sd"])["z"] == -0.3617
    assert performance_level(-1.0).startswith("Bajo")
    assert performance_level(1.0).startswith("Óptimo")
    assert performance_level(0.9556).startswith("Media")


def test_reference_cuts():
    europa = get_group("f_volley_europa")
    assert cut_cm(europa["media"], europa["sd"], 1) == 33.6

    mas = get_group("f_basket_ncaa_d1_mas_minutos")
    assert [cut_cm(mas["media"], mas["sd"], z) for z in range(-3, 4)] == [
        20.9,
        25.3,
        29.7,
        34.1,
        38.5,
        42.9,
        47.3,
    ]

    menos = get_group("f_basket_ncaa_d1_menos_minutos")
    assert cut_cm(menos["media"], menos["sd"], 3) == 40.1
    assert cut_cm(menos["media"], menos["sd"], -3) == 16.1


def test_compare_team_one_athlete():
    result = team_cmj_reference([36.6])
    assert result["available"] is False
    assert result["reason"]


def test_compare_team_three_athletes_population_sd():
    heights = [30.0, 36.0, 42.0]
    result = team_cmj_reference(heights)
    assert result["available"] is True
    assert result["media"] == statistics.fmean(heights)
    assert result["sd"] == statistics.pstdev(heights)
    assert result["n"] == 3


def test_timeline_complete_and_partial_dates():
    rows = build_jump_timeline(
        [
            {"id": 1, "date": date(2026, 12, 2), "jump_type": "SJ", "height_cm": 30},
            {"id": 2, "date": date(2026, 12, 2), "jump_type": "CMJ", "height_cm": 36.6},
            {"id": 3, "date": date(2026, 12, 2), "jump_type": "ABK", "height_cm": 41},
            {
                "id": 4,
                "date": date(2026, 12, 2),
                "jump_type": "DJ",
                "height_cm": 32,
                "box_height_cm": 40,
                "contact_time_ms": 250,
            },
            {"id": 5, "date": date(2026, 12, 1), "jump_type": "CMJ", "height_cm": 34},
        ]
    )
    assert [row["date"] for row in rows] == ["2026-12-01", "2026-12-02"]
    partial, complete = rows
    assert partial["cmj"] == 34
    assert partial["sj"] is None
    assert partial["ie"] is None
    assert partial["ic"] is None
    assert partial["rsi"] is None
    assert partial["dri"] is None
    assert complete["sj"] == 30
    assert complete["cmj"] == 36.6
    assert complete["abk"] == 41
    assert complete["dj_height"] == 32
    assert complete["ie"] == 22.0
    assert complete["ic"] == 10.7317
    assert complete["rsi"] == 1.28
    assert complete["dri"] == 1.1755


def test_compare_team_endpoint_one_and_three():
    from fastapi.testclient import TestClient

    from app.main import app

    heights = [30.0, 36.0, 42.0]
    created_athletes: list[int] = []
    team_id = None
    with TestClient(app) as client:
        from conftest import TEST_ADMIN_PASSWORD

        login = client.post("/auth/login", json={"email": "admin@ns.com", "password": TEST_ADMIN_PASSWORD})
        assert login.status_code == 200, login.text
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        try:
            team = client.post(
                "/teams",
                headers=headers,
                json={"name": f"Saltos QA {uuid.uuid4().hex[:8]}"},
            )
            assert team.status_code == 200, team.text
            team_id = team.json()["id"]
            for index, height in enumerate(heights):
                athlete = client.post(
                    "/athletes",
                    headers=headers,
                    json={
                        "name": f"Saltos QA {index}",
                        "email": f"saltos-qa-{uuid.uuid4().hex[:8]}@demo.local",
                        "team_id": team_id,
                    },
                )
                assert athlete.status_code == 200, athlete.text
                athlete_id = athlete.json()["id"]
                created_athletes.append(athlete_id)
                if index == 0:
                    jump = client.post(
                        f"/athletes/{athlete_id}/jumps",
                        headers=headers,
                        json={"date": "2026-12-02", "jump_type": "CMJ", "height_cm": height},
                    )
                    assert jump.status_code == 200, jump.text
                    alone = client.get(
                        f"/athletes/{athlete_id}/jumps/zscore?compare=team",
                        headers=headers,
                    )
                    assert alone.status_code == 200, alone.text
                    assert alone.json()["available"] is False
            for athlete_id, height in zip(created_athletes[1:], heights[1:]):
                jump = client.post(
                    f"/athletes/{athlete_id}/jumps",
                    headers=headers,
                    json={"date": "2026-12-02", "jump_type": "CMJ", "height_cm": height},
                )
                assert jump.status_code == 200, jump.text
            compared = client.get(
                f"/athletes/{created_athletes[0]}/jumps/zscore?compare=team",
                headers=headers,
            )
            assert compared.status_code == 200, compared.text
            body = compared.json()
            assert body["available"] is True
            assert body["media"] == statistics.fmean(heights)
            assert body["sd"] == statistics.pstdev(heights)
        finally:
            for athlete_id in created_athletes:
                client.delete(f"/athletes/{athlete_id}", headers=headers)
            if team_id is not None:
                client.delete(f"/teams/{team_id}", headers=headers)
