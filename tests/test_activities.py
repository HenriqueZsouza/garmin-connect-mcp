"""Ferramentas de atividades com cliente falso."""

from garmin_connect_mcp.tools.activities import (
    get_activities_by_date,
    get_activity_hr_zones,
    get_activity_splits,
    get_activity_summary,
    get_activity_weather,
    list_activities,
    rename_activity,
)
from garmin_connect_mcp.tools.common import execute
from tests.conftest import FakeGarminApi


def test_list_and_filter_activities(fake_client, fake_api: FakeGarminApi) -> None:
    fake_api.responses["get_activities"] = [
        {
            "activityId": 1,
            "activityName": "Rodagem",
            "activityType": {"typeKey": "running"},
            "startTimeLocal": "2026-12-21 06:10:00",
            "distance": 8000,
            "duration": 2520,
            "averageSpeed": 8000 / 2520,
            "averageHR": 142,
            "calories": 510,
        }
    ]
    fake_api.responses["get_activities_by_date"] = fake_api.responses["get_activities"]

    listed = list_activities(limit=5, start=0)
    assert listed["count"] == 1
    assert listed["activities"][0]["distance_km"] == 8.0
    assert listed["activities"][0]["pace"] == "5:15/km"

    filtered = get_activities_by_date("2026-12-01", "2026-12-21", "running")
    assert filtered["activity_type"] == "running"
    assert fake_api.calls[-1][2]["activitytype"] == "running"


def test_activity_detail_tools(fake_client, fake_api: FakeGarminApi) -> None:
    fake_api.responses["get_activity"] = {
        "activityId": 1,
        "activityName": "Rodagem",
        "activityTypeDTO": {"typeKey": "running"},
        "summaryDTO": {
            "distance": 5000,
            "duration": 1500,
            "movingDuration": 1480,
            "averageHR": 150,
            "maxHR": 168,
            "elevationGain": 40,
            "calories": 330,
        },
    }
    fake_api.responses["get_activity_splits"] = {"lapDTOs": []}
    fake_api.responses["get_activity_laps"] = {
        "lapDTOs": [
            {"distance": 1000, "duration": 300, "averageHR": 149, "elevationGain": 5}
        ]
    }
    fake_api.responses["get_activity_hr_in_timezones"] = [
        {"zoneNumber": 2, "secsInZone": 900, "zoneLowBoundary": 130, "zoneHighBoundary": 145}
    ]
    fake_api.responses["get_activity_weather"] = {
        "temp": 18,
        "relativeHumidity": 70,
        "windSpeed": 8,
        "weatherTypeDTO": {"desc": "Nublado"},
    }
    fake_api.responses["set_activity_name"] = {}

    summary = get_activity_summary(1)
    assert summary["activity"]["distance_km"] == 5.0
    # 5 km em 1480 s de tempo em movimento = 4:56/km
    assert summary["activity"]["pace"] == "4:56/km"

    splits = get_activity_splits(1)
    assert splits["split_count"] == 1
    assert splits["splits"][0]["pace"] == "5:00/km"

    zones = get_activity_hr_zones(1)
    assert zones["zones"][0]["zone"] == 2
    assert zones["zones"][0]["duration"] == "15:00"

    weather = get_activity_weather(1)
    assert weather["weather"]["temperature_c"] == 18
    assert weather["weather"]["condition"] == "Nublado"

    renamed = rename_activity(1, "Rodagem leve")
    assert renamed["renamed"] is True
    assert fake_api.calls[-1][1] == (1, "Rodagem leve")


def test_invalid_activity_id_returns_error(fake_client) -> None:
    result = execute(lambda: get_activity_summary(0))
    assert result["ok"] is False
    assert "activity_id" in result["error"]
