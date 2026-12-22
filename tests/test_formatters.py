"""Formatação de ritmo, duração e respostas do Garmin."""

from garmin_connect_mcp.formatters import (
    format_activity_splits,
    format_activity_summary,
    format_daily_summary,
    format_duration,
    format_hrv,
    format_pace,
    format_race_predictions,
    format_sleep,
    pace_from_distance_duration,
    pace_from_speed_mps,
)


def test_format_duration_minutes_and_hours() -> None:
    assert format_duration(65) == "1:05"
    assert format_duration(3661) == "1:01:01"
    assert format_duration(None) is None


def test_pace_conversion_from_speed_and_distance() -> None:
    # 1000 m em 300 s = 5:00/km; 1000/300 m/s ~= 3.333 m/s
    assert pace_from_speed_mps(1000 / 300) == "5:00/km"
    assert pace_from_distance_duration(10000, 3000) == "5:00/km"
    assert format_pace(330) == "5:30/km"
    assert pace_from_speed_mps(0) is None


def test_activity_summary_computes_friendly_metrics() -> None:
    summary = format_activity_summary(
        {
            "activityId": 42,
            "activityName": "Rodagem",
            "activityTypeDTO": {"typeKey": "running"},
            "summaryDTO": {
                "distance": 10000,
                "duration": 3000,
                "movingDuration": 2940,
                "averageSpeed": 1000 / 300,
                "averageHR": 148,
                "maxHR": 171,
                "averagePower": 280,
                "averageRunCadence": 176,
                "elevationGain": 82,
                "elevationLoss": 80,
                "trainingEffect": 3.2,
                "anaerobicTrainingEffect": 0.4,
                "activityTrainingLoad": 95.5,
                "calories": 640,
            },
        }
    )
    assert summary["distance_km"] == 10.0
    assert summary["duration"] == "50:00"
    assert summary["moving_time"] == "49:00"
    assert summary["pace"] == "5:00/km"
    assert summary["avg_hr"] == 148
    assert summary["training_load"] == 95.5
    assert "summaryDTO" not in summary


def test_splits_include_pace_hr_and_elevation() -> None:
    formatted = format_activity_splits(
        {
            "lapDTOs": [
                {
                    "distance": 1000,
                    "duration": 312,
                    "averageHR": 150,
                    "elevationGain": 8,
                    "elevationLoss": 3,
                }
            ]
        }
    )
    split = formatted["splits"][0]
    assert formatted["split_count"] == 1
    assert split["distance_km"] == 1.0
    assert split["pace"] == "5:12/km"
    assert split["avg_hr"] == 150
    assert split["elevation_gain_m"] == 8


def test_daily_summary_and_sleep_and_hrv() -> None:
    daily = format_daily_summary(
        {
            "calendarDate": "2026-12-22",
            "totalSteps": 8432,
            "restingHeartRate": 48,
            "averageStressLevel": 27,
            "bodyBatteryHighestValue": 88,
            "totalKilocalories": 2400,
        },
        "2026-12-22",
    )
    assert daily["steps"] == 8432
    assert daily["resting_hr"] == 48

    sleep = format_sleep(
        {
            "dailySleepDTO": {
                "calendarDate": "2026-12-22",
                "sleepTimeSeconds": 27000,
                "deepSleepSeconds": 5400,
                "lightSleepSeconds": 14400,
                "remSleepSeconds": 5400,
                "awakeSleepSeconds": 1800,
                "sleepScores": {"overall": {"value": 82, "qualifierKey": "GOOD"}},
                "averageRespirationValue": 13.4,
            },
            "avgOvernightHrv": 61,
        },
        "2026-12-22",
    )
    assert sleep["total_sleep"] == "7:30:00"
    assert sleep["sleep_score"] == 82
    assert sleep["overnight_hrv"] == 61

    hrv = format_hrv(
        {
            "hrvSummary": {
                "calendarDate": "2026-12-22",
                "lastNightAvg": 58,
                "weeklyAvg": 55,
                "status": "BALANCED",
                "baseline": {"balancedLow": 48, "balancedUpper": 68},
            }
        },
        "2026-12-22",
    )
    assert hrv["nightly_avg_ms"] == 58
    assert hrv["weekly_avg_ms"] == 55
    assert hrv["status"] == "BALANCED"
    assert hrv["baseline_low_ms"] == 48
    assert hrv["baseline_high_ms"] == 68


def test_race_predictions_format_durations() -> None:
    formatted = format_race_predictions(
        {
            "calendarDate": "2026-12-22",
            "time5K": 1320,
            "time10K": 2760,
            "timeHalfMarathon": 6120,
            "timeMarathon": 12900,
        }
    )
    assert formatted["5k"]["duration"] == "22:00"
    assert formatted["marathon"]["duration"] == "3:35:00"
