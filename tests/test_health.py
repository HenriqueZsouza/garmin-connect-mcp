"""Ferramentas de saúde e recuperação."""

from garmin_connect_mcp.tools.health import (
    get_body_battery,
    get_body_composition,
    get_daily_summary,
    get_hrv,
    get_sleep,
    get_stress,
)
from tests.conftest import FakeGarminApi


def test_health_tools_default_to_today(fake_client, fake_api: FakeGarminApi) -> None:
    fake_api.responses["get_user_summary"] = {
        "calendarDate": "2026-12-22",
        "totalSteps": 1000,
        "restingHeartRate": 47,
        "maxHeartRate": 110,
        "averageStressLevel": 22,
        "bodyBatteryHighestValue": 90,
        "totalKilocalories": 2100,
    }
    fake_api.responses["get_sleep_data"] = {
        "dailySleepDTO": {
            "sleepTimeSeconds": 25200,
            "deepSleepSeconds": 4800,
            "lightSleepSeconds": 14000,
            "remSleepSeconds": 5000,
            "awakeSleepSeconds": 1400,
            "sleepScores": {"overall": {"value": 78}},
        }
    }
    fake_api.responses["get_hrv_data"] = {
        "hrvSummary": {
            "lastNightAvg": 60,
            "weeklyAvg": 57,
            "status": "BALANCED",
            "baseline": {"balancedLow": 50, "balancedUpper": 70},
        }
    }
    fake_api.responses["get_body_battery"] = [
        {
            "date": "2026-12-22",
            "charged": 45,
            "drained": 30,
            "bodyBatteryValuesArray": [[1, 40], [2, 85], [3, 55]],
        }
    ]
    fake_api.responses["get_stress_data"] = {
        "avgStressLevel": 24,
        "maxStressLevel": 71,
        "restStressDuration": 3600,
        "highStressDuration": 600,
    }
    fake_api.responses["get_body_composition"] = {
        "dateWeightList": [
            {
                "calendarDate": "2026-12-22",
                "weight": 72400,
                "bmi": 22.4,
                "bodyFat": 14.2,
                "muscleMass": 33200,
            }
        ]
    }

    summary = get_daily_summary()
    assert summary["summary"]["date"] == "2026-12-22"
    assert summary["summary"]["steps"] == 1000
    assert fake_api.calls[-1][1] == ("2026-12-22",)

    sleep = get_sleep()
    assert sleep["sleep"]["total_sleep"] == "7:00:00"
    assert sleep["sleep"]["sleep_score"] == 78

    hrv = get_hrv("2026-12-21")
    assert hrv["hrv"]["nightly_avg_ms"] == 60
    assert fake_api.calls[-1][1] == ("2026-12-21",)

    battery = get_body_battery()
    assert battery["days"][0]["max"] == 85
    assert battery["days"][0]["min"] == 40

    stress = get_stress()
    assert stress["stress"]["avg_stress"] == 24
    assert stress["stress"]["rest_minutes"] == 60

    composition = get_body_composition("2026-12-01", "2026-12-22")
    assert composition["measurements"][0]["weight_kg"] == 72.4
    assert composition["measurements"][0]["body_fat_percent"] == 14.2
