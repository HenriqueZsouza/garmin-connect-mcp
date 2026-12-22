"""Ferramentas de treino e desempenho."""

from garmin_connect_mcp.tools.training import (
    get_endurance_score,
    get_lactate_threshold,
    get_personal_records,
    get_race_predictions,
    get_training_readiness,
    get_training_status,
    list_gear,
)
from tests.conftest import FakeGarminApi


def test_training_tools(fake_client, fake_api: FakeGarminApi) -> None:
    fake_api.responses["get_training_readiness"] = [
        {
            "calendarDate": "2026-12-22",
            "score": 74,
            "level": "HIGH",
            "feedbackShort": "Pronto para treinar",
            "sleepScore": 80,
            "recoveryTime": 12,
        }
    ]
    fake_api.responses["get_training_status"] = {
        "mostRecentTrainingStatus": {
            "latestTrainingStatusData": {
                "123": {
                    "trainingStatus": 3,
                    "trainingStatusFeedbackPhrase": "PRODUCTIVE",
                    "acuteTrainingLoadDTO": {"dailyTrainingLoadAcute": 420},
                }
            }
        },
        "mostRecentVO2Max": {"generic": {"vo2MaxPreciseValue": 54.2}},
        "mostRecentTrainingLoadBalance": {
            "metricsTrainingLoadBalanceDTOMap": {
                "123": {
                    "trainingBalanceFeedbackPhrase": "BALANCED",
                    "monthlyLoadAerobicLow": 300,
                    "monthlyLoadAerobicHigh": 180,
                    "monthlyLoadAnaerobic": 90,
                }
            }
        },
    }
    fake_api.responses["get_lactate_threshold"] = {
        "speed_and_heart_rate": {
            "calendarDate": "2026-12-20",
            "heartRate": 172,
            "speed": 1000 / 270,
        },
        "power": {"functionalThresholdPower": 310},
    }
    fake_api.responses["get_personal_record"] = [
        {
            "typeId": 3,
            "activityType": "running",
            "value": 1180,
            "activityId": 55,
            "prStartTimeLocal": "2026-11-02 07:00:00",
        }
    ]
    fake_api.responses["get_race_predictions"] = {
        "time5K": 1200,
        "time10K": 2520,
        "timeHalfMarathon": 5580,
        "timeMarathon": 11820,
    }
    fake_api.responses["get_endurance_score"] = {
        "enduranceScoreDTO": {
            "calendarDate": "2026-12-22",
            "overallScore": 7100,
            "classification": "WELL_TRAINED",
        }
    }
    fake_api.responses["get_gear_list"] = [
        {
            "uuid": "11111111-1111-1111-1111-111111111111",
            "displayName": "Tênis de prova",
            "gearTypeName": "SHOES",
            "gearMakeName": "Marca",
        }
    ]
    fake_api.responses["get_gear_stats"] = {"totalDistance": 420000, "totalActivities": 38}

    readiness = get_training_readiness()
    assert readiness["readiness"]["score"] == 74

    status = get_training_status()
    assert status["training_status"]["status"] == "PRODUCTIVE"
    assert status["training_status"]["vo2max_running"] == 54.2
    assert status["training_status"]["load_balance_feedback"] == "BALANCED"

    lactate = get_lactate_threshold()
    assert lactate["lactate_threshold"]["heart_rate_bpm"] == 172
    assert lactate["lactate_threshold"]["pace"] == "4:30/km"
    assert lactate["lactate_threshold"]["power_w"] == 310

    records = get_personal_records()
    assert records["records"][0]["label"] == "5 km"
    assert records["records"][0]["value"] == "19:40"

    predictions = get_race_predictions()
    assert predictions["predictions"]["5k"]["duration"] == "20:00"

    endurance = get_endurance_score()
    assert endurance["endurance"]["score"] == 7100

    gear = list_gear()
    assert gear["gear"][0]["name"] == "Tênis de prova"
    assert gear["gear"][0]["distance_km"] == 420.0
    assert gear["gear"][0]["activities"] == 38
