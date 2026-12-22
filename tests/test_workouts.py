"""Montagem de treinos de corrida e ferramentas de workout."""

from __future__ import annotations

import pytest

from garmin_connect_mcp.tools.common import ToolInputError, execute
from garmin_connect_mcp.tools.workouts import (
    build_running_workout,
    create_running_workout,
    get_workout,
    list_workouts,
    schedule_workout,
)
from tests.conftest import FakeGarminApi


def test_build_running_workout_interval_block() -> None:
    workout = build_running_workout(
        "Tiros 6x800",
        [
            {"type": "warmup", "duration_minutes": 15},
            {
                "type": "repeat",
                "iterations": 6,
                "steps": [
                    {"type": "interval", "distance_meters": 800, "pace": "4:20/km"},
                    {"type": "recovery", "duration_seconds": 120},
                ],
            },
            {"type": "cooldown", "duration_minutes": 10},
        ],
        "Sessão de limiar",
    )
    payload = workout.to_dict()
    assert payload["workoutName"] == "Tiros 6x800"
    assert payload["description"] == "Sessão de limiar"
    steps = payload["workoutSegments"][0]["workoutSteps"]
    assert steps[0]["stepType"]["stepTypeKey"] == "warmup"
    assert steps[0]["endConditionValue"] == 900
    repeat = steps[1]
    assert repeat["type"] == "RepeatGroupDTO"
    assert repeat["numberOfIterations"] == 6
    interval = repeat["workoutSteps"][0]
    assert interval["endCondition"]["conditionTypeKey"] == "distance"
    assert interval["endConditionValue"] == 800
    assert interval["targetType"]["workoutTargetTypeKey"] == "pace.zone"
    assert interval["targetValueOne"] < interval["targetValueTwo"]
    assert steps[2]["stepType"]["stepTypeKey"] == "cooldown"
    assert workout.estimatedDurationInSecs > 0


def test_hr_zone_target_and_invalid_step() -> None:
    workout = build_running_workout(
        "Rodagem Z2",
        [{"type": "interval", "duration_minutes": 40, "hr_zone": 2}],
    )
    step = workout.to_dict()["workoutSegments"][0]["workoutSteps"][0]
    assert step["zoneNumber"] == 2
    assert step["targetType"]["workoutTargetTypeKey"] == "heart.rate.zone"

    with pytest.raises(ToolInputError):
        build_running_workout("Vazio", [])
    with pytest.raises(ToolInputError):
        build_running_workout("Ruim", [{"type": "interval"}])


def test_workout_tools(fake_client, fake_api: FakeGarminApi) -> None:
    fake_api.responses["get_workouts"] = [
        {
            "workoutId": 9,
            "workoutName": "Longão",
            "sportType": {"sportTypeKey": "running"},
            "estimatedDurationInSecs": 5400,
        }
    ]
    fake_api.responses["get_workout_by_id"] = {
        "workoutId": 9,
        "workoutName": "Longão",
        "sportType": {"sportTypeKey": "running"},
        "estimatedDurationInSecs": 5400,
        "workoutSegments": [
            {
                "workoutSteps": [
                    {
                        "stepOrder": 1,
                        "stepType": {"stepTypeKey": "interval"},
                        "endCondition": {"conditionTypeKey": "time"},
                        "endConditionValue": 5400,
                        "targetType": {"workoutTargetTypeKey": "no.target"},
                    }
                ]
            }
        ],
    }
    fake_api.responses["upload_running_workout"] = {
        "workoutId": 77,
        "workoutName": "Tiros",
        "sportType": {"sportTypeKey": "running"},
    }
    fake_api.responses["schedule_workout"] = {"workoutScheduleId": 5}

    listed = list_workouts()
    assert listed["workouts"][0]["workout_id"] == 9
    assert listed["workouts"][0]["estimated_duration"] == "1:30:00"

    detail = get_workout(9)
    assert detail["workout"]["steps"][0]["duration"] == "1:30:00"

    created = create_running_workout(
        "Tiros",
        [{"type": "warmup", "duration_minutes": 10}],
    )
    assert created["workout_id"] == 77
    uploaded = fake_api.calls[-1][1][0]
    assert uploaded.workoutName == "Tiros"

    scheduled = schedule_workout(77, "2026-12-23")
    assert scheduled["scheduled"] is True
    assert scheduled["date"] == "2026-12-23"


def test_create_workout_validation_error_is_structured(fake_client) -> None:
    result = execute(lambda: create_running_workout("", [{"type": "warmup", "duration_minutes": 5}]))
    assert result["ok"] is False
    assert "name" in result["error"]
