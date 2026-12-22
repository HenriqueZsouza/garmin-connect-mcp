"""Normaliza respostas do Garmin Connect em dicionários curtos para o modelo."""

from __future__ import annotations

from typing import Any

RUNNING_PR_TYPES = {
    1: "1 km",
    2: "1 milha",
    3: "5 km",
    4: "10 km",
    5: "meia maratona",
    6: "maratona",
    7: "corrida mais longa",
}


def as_number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return None
    return None


def as_int(value: Any) -> int | None:
    number = as_number(value)
    if number is None:
        return None
    return int(round(number))


def first_present(data: dict[str, Any] | None, *keys: str) -> Any:
    if not isinstance(data, dict):
        return None
    for key in keys:
        if key in data and data[key] is not None:
            return data[key]
    return None


def meters_to_km(meters: Any, digits: int = 2) -> float | None:
    number = as_number(meters)
    if number is None:
        return None
    return round(number / 1000.0, digits)


def grams_to_kg(grams: Any, digits: int = 1) -> float | None:
    number = as_number(grams)
    if number is None:
        return None
    # Garmin costuma enviar peso em gramas. Valores pequenos já estão em kg.
    if number > 500:
        return round(number / 1000.0, digits)
    return round(number, digits)


def format_duration(seconds: Any) -> str | None:
    number = as_number(seconds)
    if number is None or number < 0:
        return None
    total = int(round(number))
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def format_pace(seconds_per_km: Any) -> str | None:
    number = as_number(seconds_per_km)
    if number is None or number <= 0:
        return None
    total = int(round(number))
    minutes, secs = divmod(total, 60)
    return f"{minutes}:{secs:02d}/km"


def pace_from_speed_mps(speed_mps: Any) -> str | None:
    speed = as_number(speed_mps)
    if speed is None or speed <= 0:
        return None
    # Velocidade de corrida/ciclismo em m/s fica bem abaixo de 20.
    if speed > 20:
        return None
    return format_pace(1000.0 / speed)


def pace_from_distance_duration(distance_m: Any, duration_s: Any) -> str | None:
    distance = as_number(distance_m)
    duration = as_number(duration_s)
    if distance is None or duration is None or distance <= 0 or duration <= 0:
        return None
    return format_pace(duration / (distance / 1000.0))


def speed_mps_to_kmh(speed_mps: Any) -> float | None:
    speed = as_number(speed_mps)
    if speed is None:
        return None
    return round(speed * 3.6, 2)


def compact(data: dict[str, Any]) -> dict[str, Any]:
    """Remove chaves com valor None para manter a resposta curta."""
    return {key: value for key, value in data.items() if value is not None}


def _activity_type(item: dict[str, Any]) -> str | None:
    raw = first_present(item, "activityType", "activityTypeDTO")
    if isinstance(raw, dict):
        return first_present(raw, "typeKey", "typeId")
    if isinstance(raw, str):
        return raw
    return None


def _summary_block(activity: dict[str, Any]) -> dict[str, Any]:
    summary = activity.get("summaryDTO")
    if isinstance(summary, dict):
        merged = dict(activity)
        merged.update(summary)
        return merged
    return activity


def format_activity_brief(item: dict[str, Any]) -> dict[str, Any]:
    distance_m = first_present(item, "distance", "distanceMeters")
    duration_s = first_present(item, "duration", "elapsedDuration", "movingDuration")
    speed = first_present(item, "averageSpeed")
    return compact(
        {
            "activity_id": first_present(item, "activityId", "activity_id"),
            "name": first_present(item, "activityName", "name"),
            "type": _activity_type(item),
            "start_time": first_present(item, "startTimeLocal", "startTimeGMT"),
            "distance_km": meters_to_km(distance_m),
            "duration": format_duration(duration_s),
            "duration_seconds": as_int(duration_s),
            "pace": pace_from_speed_mps(speed)
            or pace_from_distance_duration(distance_m, duration_s),
            "avg_hr": as_int(first_present(item, "averageHR", "avgHr")),
            "max_hr": as_int(first_present(item, "maxHR", "maxHr")),
            "calories": as_int(first_present(item, "calories")),
            "elevation_gain_m": as_int(first_present(item, "elevationGain")),
        }
    )


def format_activity_list(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, dict):
        items = first_present(payload, "activityList", "activities") or []
    elif isinstance(payload, list):
        items = payload
    else:
        items = []
    return [format_activity_brief(item) for item in items if isinstance(item, dict)]


def format_activity_summary(activity: dict[str, Any]) -> dict[str, Any]:
    data = _summary_block(activity if isinstance(activity, dict) else {})
    distance_m = first_present(data, "distance", "distanceMeters")
    duration_s = first_present(data, "duration", "elapsedDuration")
    moving_s = first_present(data, "movingDuration", "movingDurationSeconds")
    speed = first_present(data, "averageSpeed")
    return compact(
        {
            "activity_id": first_present(data, "activityId"),
            "name": first_present(data, "activityName"),
            "type": _activity_type(data) or _activity_type(activity),
            "start_time": first_present(data, "startTimeLocal", "startTimeGMT"),
            "distance_km": meters_to_km(distance_m),
            "duration": format_duration(duration_s),
            "duration_seconds": as_int(duration_s),
            "moving_time": format_duration(moving_s),
            "moving_time_seconds": as_int(moving_s),
            "pace": pace_from_speed_mps(speed)
            or pace_from_distance_duration(distance_m, moving_s or duration_s),
            "avg_speed_kmh": speed_mps_to_kmh(speed),
            "avg_hr": as_int(first_present(data, "averageHR")),
            "max_hr": as_int(first_present(data, "maxHR")),
            "avg_power_w": as_int(first_present(data, "averagePower", "avgPower")),
            "max_power_w": as_int(first_present(data, "maxPower")),
            "normalized_power_w": as_int(first_present(data, "normPower", "normalizedPower")),
            "avg_cadence": as_int(
                first_present(
                    data,
                    "averageRunCadence",
                    "averageRunningCadenceInStepsPerMinute",
                    "averageBikeCadence",
                    "averageCadence",
                )
            ),
            "max_cadence": as_int(
                first_present(data, "maxRunCadence", "maxBikeCadence", "maxCadence")
            ),
            "elevation_gain_m": as_int(first_present(data, "elevationGain")),
            "elevation_loss_m": as_int(first_present(data, "elevationLoss")),
            "aerobic_training_effect": as_number(
                first_present(data, "trainingEffect", "aerobicTrainingEffect")
            ),
            "anaerobic_training_effect": as_number(
                first_present(data, "anaerobicTrainingEffect")
            ),
            "training_load": as_number(
                first_present(data, "activityTrainingLoad", "trainingLoad")
            ),
            "calories": as_int(first_present(data, "calories")),
        }
    )


def _split_items(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if not isinstance(payload, dict):
        return []
    for key in ("lapDTOs", "splits", "laps"):
        value = payload.get(key)
        if isinstance(value, list):
            return [item for item in value if isinstance(item, dict)]
    return []


def format_activity_splits(payload: Any) -> dict[str, Any]:
    splits = []
    for index, item in enumerate(_split_items(payload), start=1):
        distance_m = first_present(item, "distance", "distanceMeters")
        duration_s = first_present(item, "duration", "elapsedDuration", "movingDuration")
        speed = first_present(item, "averageSpeed")
        splits.append(
            compact(
                {
                    "index": first_present(item, "lapIndex", "messageIndex") or index,
                    "distance_km": meters_to_km(distance_m),
                    "duration": format_duration(duration_s),
                    "duration_seconds": as_int(duration_s),
                    "pace": pace_from_speed_mps(speed)
                    or pace_from_distance_duration(distance_m, duration_s),
                    "avg_hr": as_int(first_present(item, "averageHR", "avgHr")),
                    "max_hr": as_int(first_present(item, "maxHR")),
                    "elevation_gain_m": as_int(first_present(item, "elevationGain")),
                    "elevation_loss_m": as_int(first_present(item, "elevationLoss")),
                    "avg_cadence": as_int(
                        first_present(item, "averageRunCadence", "averageCadence")
                    ),
                }
            )
        )
    return {"split_count": len(splits), "splits": splits}


def format_hr_zones(payload: Any) -> dict[str, Any]:
    if isinstance(payload, dict):
        zones_raw = first_present(payload, "zones", "heartRateZones") or payload
        if isinstance(zones_raw, dict):
            zones_raw = list(zones_raw.values())
    elif isinstance(payload, list):
        zones_raw = payload
    else:
        zones_raw = []

    zones = []
    total_seconds = 0
    for item in zones_raw:
        if not isinstance(item, dict):
            continue
        seconds = as_int(first_present(item, "secsInZone", "seconds", "timeInZone"))
        if seconds:
            total_seconds += seconds
        zones.append(
            compact(
                {
                    "zone": as_int(first_present(item, "zoneNumber", "zone")),
                    "seconds": seconds,
                    "duration": format_duration(seconds),
                    "low_bpm": as_int(
                        first_present(item, "zoneLowBoundary", "lowBoundary", "minHr")
                    ),
                    "high_bpm": as_int(
                        first_present(item, "zoneHighBoundary", "highBoundary", "maxHr")
                    ),
                }
            )
        )
    return {
        "total_seconds": total_seconds or None,
        "total_duration": format_duration(total_seconds) if total_seconds else None,
        "zones": zones,
    }


def format_activity_weather(payload: Any) -> dict[str, Any]:
    data = payload if isinstance(payload, dict) else {}
    weather_type = data.get("weatherTypeDTO")
    description = None
    if isinstance(weather_type, dict):
        description = first_present(weather_type, "desc", "weatherTypeDesc", "typeDesc")
    return compact(
        {
            "temperature_c": as_number(first_present(data, "temp", "temperature")),
            "apparent_temperature_c": as_number(
                first_present(data, "apparentTemp", "apparentTemperature")
            ),
            "humidity_percent": as_int(
                first_present(data, "relativeHumidity", "humidity")
            ),
            "wind_speed": as_number(first_present(data, "windSpeed")),
            "wind_direction": first_present(data, "windDirectionCompassPoint", "windDirection"),
            "condition": description or first_present(data, "weatherType"),
            "observed_at": first_present(data, "issueDate", "observationTime"),
        }
    )


def format_daily_summary(payload: Any, day: str) -> dict[str, Any]:
    data = payload if isinstance(payload, dict) else {}
    return compact(
        {
            "date": first_present(data, "calendarDate") or day,
            "steps": as_int(first_present(data, "totalSteps", "steps")),
            "step_goal": as_int(first_present(data, "dailyStepGoal", "stepGoal")),
            "distance_km": meters_to_km(first_present(data, "totalDistanceMeters")),
            "resting_hr": as_int(first_present(data, "restingHeartRate")),
            "avg_hr": as_int(
                first_present(data, "averageHeartRate", "avgHeartRate", "minAvgHeartRate")
            ),
            "max_hr": as_int(first_present(data, "maxHeartRate")),
            "min_hr": as_int(first_present(data, "minHeartRate")),
            "avg_stress": as_int(first_present(data, "averageStressLevel")),
            "max_stress": as_int(first_present(data, "maxStressLevel")),
            "body_battery_high": as_int(
                first_present(data, "bodyBatteryHighestValue", "bodyBatteryMostRecentValue")
            ),
            "body_battery_low": as_int(first_present(data, "bodyBatteryLowestValue")),
            "body_battery_charged": as_int(first_present(data, "bodyBatteryChargedValue")),
            "body_battery_drained": as_int(first_present(data, "bodyBatteryDrainedValue")),
            "calories_total": as_int(first_present(data, "totalKilocalories")),
            "calories_active": as_int(first_present(data, "activeKilocalories")),
            "calories_bmr": as_int(first_present(data, "bmrKilocalories")),
            "floors_climbed": as_int(first_present(data, "floorsAscended")),
            "intensity_minutes": as_int(
                first_present(data, "moderateIntensityMinutes", "intensityMinutes")
            ),
        }
    )


def format_sleep(payload: Any, day: str) -> dict[str, Any]:
    root = payload if isinstance(payload, dict) else {}
    data = root.get("dailySleepDTO") if isinstance(root.get("dailySleepDTO"), dict) else root
    scores = data.get("sleepScores") if isinstance(data.get("sleepScores"), dict) else {}
    overall = scores.get("overall") if isinstance(scores.get("overall"), dict) else {}
    total = first_present(data, "sleepTimeSeconds", "totalSleepSeconds")
    return compact(
        {
            "date": first_present(data, "calendarDate") or day,
            "total_sleep": format_duration(total),
            "total_sleep_seconds": as_int(total),
            "deep": format_duration(first_present(data, "deepSleepSeconds")),
            "light": format_duration(first_present(data, "lightSleepSeconds")),
            "rem": format_duration(first_present(data, "remSleepSeconds")),
            "awake": format_duration(first_present(data, "awakeSleepSeconds")),
            "deep_seconds": as_int(first_present(data, "deepSleepSeconds")),
            "light_seconds": as_int(first_present(data, "lightSleepSeconds")),
            "rem_seconds": as_int(first_present(data, "remSleepSeconds")),
            "awake_seconds": as_int(first_present(data, "awakeSleepSeconds")),
            "sleep_score": as_int(
                first_present(overall, "value") or first_present(data, "sleepScore")
            ),
            "sleep_score_qualifier": first_present(overall, "qualifierKey"),
            "overnight_hrv": as_number(
                first_present(root, "avgOvernightHrv", "hrvAverage")
                or first_present(data, "avgOvernightHrv")
            ),
            "avg_respiration": as_number(
                first_present(data, "averageRespirationValue", "avgRespiration")
            ),
            "avg_spo2": as_number(first_present(data, "averageSpO2Value")),
            "resting_hr": as_int(first_present(root, "restingHeartRate")),
        }
    )


def format_hrv(payload: Any, day: str) -> dict[str, Any]:
    root = payload if isinstance(payload, dict) else {}
    summary = root.get("hrvSummary") if isinstance(root.get("hrvSummary"), dict) else root
    baseline = summary.get("baseline") if isinstance(summary.get("baseline"), dict) else {}
    return compact(
        {
            "date": first_present(summary, "calendarDate") or day,
            "nightly_avg_ms": as_number(
                first_present(summary, "lastNightAvg", "lastNightAverage")
            ),
            "weekly_avg_ms": as_number(first_present(summary, "weeklyAvg", "weeklyAverage")),
            "status": first_present(summary, "status", "hrvStatus"),
            "feedback": first_present(summary, "feedbackPhrase"),
            "baseline_low_ms": as_number(
                first_present(baseline, "balancedLow", "lowUpper", "markerValue")
            ),
            "baseline_high_ms": as_number(
                first_present(baseline, "balancedUpper", "highUpper")
            ),
            "baseline_low_upper_ms": as_number(first_present(baseline, "lowUpper")),
        }
    )


def _battery_levels(values: Any) -> list[int]:
    levels: list[int] = []
    if not isinstance(values, list):
        return levels
    for item in values:
        if isinstance(item, (list, tuple)) and len(item) >= 2:
            level = as_int(item[1])
        elif isinstance(item, dict):
            level = as_int(first_present(item, "value", "bodyBattery", "level"))
        else:
            level = as_int(item)
        if level is not None:
            levels.append(level)
    return levels


def format_body_battery_day(payload: Any) -> dict[str, Any]:
    data = payload if isinstance(payload, dict) else {}
    levels = _battery_levels(
        first_present(data, "bodyBatteryValuesArray", "bodyBatteryValues")
    )
    return compact(
        {
            "date": first_present(data, "date", "calendarDate"),
            "charged": as_int(first_present(data, "charged")),
            "drained": as_int(first_present(data, "drained")),
            "start": levels[0] if levels else as_int(first_present(data, "startValue")),
            "end": levels[-1] if levels else as_int(first_present(data, "endValue")),
            "min": min(levels) if levels else None,
            "max": max(levels) if levels else None,
            "samples": len(levels) or None,
        }
    )


def format_body_battery(payload: Any) -> dict[str, Any]:
    if isinstance(payload, list):
        days = [format_body_battery_day(item) for item in payload if isinstance(item, dict)]
    elif isinstance(payload, dict):
        days = [format_body_battery_day(payload)]
    else:
        days = []
    return {"days": days}


def format_stress(payload: Any, day: str) -> dict[str, Any]:
    data = payload if isinstance(payload, dict) else {}
    return compact(
        {
            "date": first_present(data, "calendarDate") or day,
            "avg_stress": as_int(first_present(data, "avgStressLevel", "averageStressLevel")),
            "max_stress": as_int(first_present(data, "maxStressLevel")),
            "rest_minutes": _seconds_to_minutes(
                first_present(data, "restStressDuration", "restDuration")
            ),
            "low_minutes": _seconds_to_minutes(
                first_present(data, "lowStressDuration", "lowDuration")
            ),
            "medium_minutes": _seconds_to_minutes(
                first_present(data, "mediumStressDuration", "mediumDuration")
            ),
            "high_minutes": _seconds_to_minutes(
                first_present(data, "highStressDuration", "highDuration")
            ),
        }
    )


def _seconds_to_minutes(value: Any) -> int | None:
    seconds = as_number(value)
    if seconds is None:
        return None
    return int(round(seconds / 60.0))


def format_body_composition(payload: Any) -> dict[str, Any]:
    if isinstance(payload, dict):
        entries = first_present(payload, "dateWeightList", "weightList") or []
        if not entries and any(key in payload for key in ("weight", "bmi", "bodyFat")):
            entries = [payload]
    elif isinstance(payload, list):
        entries = payload
    else:
        entries = []

    measurements = []
    for item in entries:
        if not isinstance(item, dict):
            continue
        measurements.append(
            compact(
                {
                    "date": first_present(item, "calendarDate", "date", "samplePk"),
                    "weight_kg": grams_to_kg(first_present(item, "weight")),
                    "bmi": as_number(first_present(item, "bmi")),
                    "body_fat_percent": as_number(first_present(item, "bodyFat")),
                    "body_water_percent": as_number(first_present(item, "bodyWater")),
                    "muscle_mass_kg": grams_to_kg(first_present(item, "muscleMass")),
                    "bone_mass_kg": grams_to_kg(first_present(item, "boneMass")),
                }
            )
        )
    return {"measurements": measurements}


def _first_mapping(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        if value and all(isinstance(item, dict) for item in value.values()):
            # Mapas indexados por device id.
            for item in value.values():
                if isinstance(item, dict) and item:
                    return item
        return value
    if isinstance(value, list):
        for item in value:
            if isinstance(item, dict):
                return item
    return {}


def format_training_readiness(payload: Any, day: str) -> dict[str, Any]:
    data = _first_mapping(payload)
    return compact(
        {
            "date": first_present(data, "calendarDate") or day,
            "score": as_int(first_present(data, "score", "trainingReadinessScore")),
            "level": first_present(data, "level", "trainingReadinessLevel"),
            "feedback": first_present(
                data, "feedbackShort", "feedbackLong", "feedbackPhrase"
            ),
            "sleep_score": as_int(first_present(data, "sleepScore")),
            "recovery_time_hours": as_number(
                first_present(data, "recoveryTime", "recoveryTimeHours")
            ),
            "hrv_status": first_present(data, "hrvStatus", "hrvWeeklyAverage"),
            "acute_load": as_number(first_present(data, "acuteLoad")),
            "input_context": first_present(data, "inputContext"),
        }
    )


def format_training_status(payload: Any, day: str) -> dict[str, Any]:
    root = payload if isinstance(payload, dict) else {}
    status_root = root.get("mostRecentTrainingStatus")
    status_data = {}
    if isinstance(status_root, dict):
        status_data = _first_mapping(status_root.get("latestTrainingStatusData"))
        if not status_data:
            status_data = status_root

    vo2_root = root.get("mostRecentVO2Max")
    vo2 = {}
    if isinstance(vo2_root, dict):
        generic = vo2_root.get("generic")
        vo2 = generic if isinstance(generic, dict) else vo2_root

    balance_root = root.get("mostRecentTrainingLoadBalance")
    balance = {}
    if isinstance(balance_root, dict):
        balance = _first_mapping(
            balance_root.get("metricsTrainingLoadBalanceDTOMap") or balance_root
        )

    acute = status_data.get("acuteTrainingLoadDTO")
    acute_data = acute if isinstance(acute, dict) else {}

    return compact(
        {
            "date": day,
            "status": first_present(
                status_data, "trainingStatusFeedbackPhrase", "trainingStatus"
            ),
            "status_code": as_int(first_present(status_data, "trainingStatus")),
            "vo2max_running": as_number(
                first_present(vo2, "vo2MaxPreciseValue", "vo2MaxValue")
            ),
            "acute_load": as_number(
                first_present(acute_data, "dailyTrainingLoadAcute", "acwrPercent")
            ),
            "load_balance_feedback": first_present(
                balance, "trainingBalanceFeedbackPhrase"
            ),
            "aerobic_low_load": as_number(first_present(balance, "monthlyLoadAerobicLow")),
            "aerobic_high_load": as_number(
                first_present(balance, "monthlyLoadAerobicHigh")
            ),
            "anaerobic_load": as_number(first_present(balance, "monthlyLoadAnaerobic")),
        }
    )


def format_lactate_threshold(payload: Any) -> dict[str, Any]:
    data = payload if isinstance(payload, dict) else {}
    speed_hr = data.get("speed_and_heart_rate")
    speed_hr = speed_hr if isinstance(speed_hr, dict) else data
    power = data.get("power")
    power = power if isinstance(power, dict) else {}
    speed = as_number(first_present(speed_hr, "speed"))
    return compact(
        {
            "date": first_present(speed_hr, "calendarDate"),
            "heart_rate_bpm": as_int(
                first_present(speed_hr, "heartRate", "hearRate")
            ),
            "speed_mps": speed,
            "pace": pace_from_speed_mps(speed),
            "power_w": as_int(
                first_present(
                    power,
                    "functionalThresholdPower",
                    "power",
                    "ftp",
                )
            ),
            "power_to_weight": as_number(first_present(power, "powerToWeight")),
        }
    )


def format_personal_records(payload: Any) -> dict[str, Any]:
    if isinstance(payload, list):
        entries = payload
    elif isinstance(payload, dict):
        entries = first_present(payload, "personalRecords", "records") or []
        if isinstance(entries, dict):
            entries = list(entries.values())
    else:
        entries = []

    records = []
    for item in entries:
        if not isinstance(item, dict):
            continue
        type_id = as_int(first_present(item, "typeId", "prTypeId"))
        activity_type = first_present(item, "activityType", "activityTypeKey")
        value = as_number(first_present(item, "value"))
        label = None
        if activity_type == "running" and type_id in RUNNING_PR_TYPES:
            label = RUNNING_PR_TYPES[type_id]
        formatted_value: Any = value
        unit = None
        if type_id == 7 and value is not None:
            formatted_value = meters_to_km(value)
            unit = "km"
        elif value is not None and type_id in {1, 2, 3, 4, 5, 6}:
            formatted_value = format_duration(value)
            unit = "duration"
        records.append(
            compact(
                {
                    "label": label or first_present(item, "prTypeLabelKey", "typeKey"),
                    "activity_type": activity_type,
                    "type_id": type_id,
                    "value": formatted_value,
                    "unit": unit,
                    "raw_value": value,
                    "activity_id": first_present(item, "activityId"),
                    "date": first_present(
                        item, "prStartTimeLocal", "activityStartDateTimeLocal", "startTimeLocal"
                    ),
                }
            )
        )
    return {"records": records}


def format_race_predictions(payload: Any) -> dict[str, Any]:
    data: dict[str, Any]
    if isinstance(payload, list):
        data = next((item for item in reversed(payload) if isinstance(item, dict)), {})
    elif isinstance(payload, dict):
        nested = first_present(payload, "racePredictions", "predictions")
        if isinstance(nested, list):
            data = next((item for item in reversed(nested) if isinstance(item, dict)), payload)
        else:
            data = payload
    else:
        data = {}

    def _prediction(seconds_key: str) -> dict[str, Any] | None:
        seconds = as_number(first_present(data, seconds_key))
        if seconds is None:
            return None
        return {"seconds": as_int(seconds), "duration": format_duration(seconds)}

    return compact(
        {
            "date": first_present(data, "calendarDate", "fromCalendarDate"),
            "5k": _prediction("time5K"),
            "10k": _prediction("time10K"),
            "half_marathon": _prediction("timeHalfMarathon"),
            "marathon": _prediction("timeMarathon"),
        }
    )


def format_endurance_score(payload: Any, day: str) -> dict[str, Any]:
    root = payload if isinstance(payload, dict) else {}
    data = root.get("enduranceScoreDTO")
    if not isinstance(data, dict):
        data = root
    return compact(
        {
            "date": first_present(data, "calendarDate") or day,
            "score": as_int(first_present(data, "overallScore", "enduranceScore", "score")),
            "classification": first_present(data, "classification", "classificationId"),
            "feedback": first_present(data, "feedbackPhrase"),
            "contributors": _compact_contributors(data.get("contributors")),
        }
    )


def _compact_contributors(value: Any) -> list[dict[str, Any]] | None:
    if not isinstance(value, list):
        return None
    items = []
    for item in value[:8]:
        if not isinstance(item, dict):
            continue
        items.append(
            compact(
                {
                    "activity_type": first_present(item, "activityTypeKey", "activityType"),
                    "contribution": as_number(first_present(item, "contribution")),
                }
            )
        )
    return items or None


def format_gear_item(item: dict[str, Any], stats: dict[str, Any] | None = None) -> dict[str, Any]:
    stats = stats or {}
    distance = first_present(
        stats, "totalDistance", "distance"
    ) or first_present(item, "totalDistance", "distanceUsed", "maximumMeters")
    # Distância de equipamento às vezes vem em metros, às vezes já em km.
    distance_km = None
    number = as_number(distance)
    if number is not None:
        distance_km = round(number / 1000.0, 1) if number > 1000 else round(number, 1)
    gear_type = first_present(item, "gearTypeName", "gearType", "typeName")
    if isinstance(gear_type, dict):
        gear_type = first_present(gear_type, "typeKey", "typeName", "gearTypeName")
    return compact(
        {
            "uuid": first_present(item, "uuid", "gearPk", "gearUUID"),
            "name": first_present(item, "displayName", "customMakeModel", "gearName", "name"),
            "type": gear_type,
            "brand": first_present(item, "gearMakeName", "brandName", "makeName"),
            "model": first_present(item, "gearModelName", "modelName"),
            "status": first_present(item, "gearStatusName", "status"),
            "distance_km": distance_km,
            "activities": as_int(
                first_present(stats, "totalActivities", "activityCount")
                or first_present(item, "totalActivities")
            ),
            "first_use": first_present(item, "dateBegin", "firstUseDate"),
        }
    )


def format_workout_brief(item: dict[str, Any]) -> dict[str, Any]:
    sport = item.get("sportType")
    sport_key = None
    if isinstance(sport, dict):
        sport_key = first_present(sport, "sportTypeKey", "sportTypeId")
    elif isinstance(sport, str):
        sport_key = sport
    duration = first_present(item, "estimatedDurationInSecs", "estimatedDuration")
    return compact(
        {
            "workout_id": first_present(item, "workoutId", "workout_id"),
            "name": first_present(item, "workoutName", "name"),
            "sport": sport_key,
            "estimated_duration": format_duration(duration),
            "estimated_duration_seconds": as_int(duration),
            "updated": first_present(item, "updatedDate", "createdDate"),
        }
    )


def format_workout_list(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        items = payload
    elif isinstance(payload, dict):
        items = first_present(payload, "workouts", "workoutList") or []
    else:
        items = []
    return [format_workout_brief(item) for item in items if isinstance(item, dict)]


def _format_workout_step(step: dict[str, Any]) -> dict[str, Any]:
    step_type = step.get("stepType")
    type_key = None
    if isinstance(step_type, dict):
        type_key = first_present(step_type, "stepTypeKey")
    end_condition = step.get("endCondition")
    condition_key = None
    if isinstance(end_condition, dict):
        condition_key = first_present(end_condition, "conditionTypeKey")
    target = step.get("targetType")
    target_key = None
    if isinstance(target, dict):
        target_key = first_present(target, "workoutTargetTypeKey")

    formatted = compact(
        {
            "order": as_int(first_present(step, "stepOrder")),
            "type": type_key or first_present(step, "type"),
            "end_condition": condition_key,
            "end_value": as_number(first_present(step, "endConditionValue")),
            "target": target_key,
            "target_low": as_number(first_present(step, "targetValueOne")),
            "target_high": as_number(first_present(step, "targetValueTwo")),
            "zone": as_int(first_present(step, "zoneNumber")),
            "iterations": as_int(first_present(step, "numberOfIterations")),
            "description": first_present(step, "description"),
        }
    )
    children = step.get("workoutSteps")
    if isinstance(children, list):
        formatted["steps"] = [
            _format_workout_step(child) for child in children if isinstance(child, dict)
        ]
    if condition_key == "time" and formatted.get("end_value") is not None:
        formatted["duration"] = format_duration(formatted["end_value"])
    if condition_key == "distance" and formatted.get("end_value") is not None:
        formatted["distance_km"] = meters_to_km(formatted["end_value"])
    return formatted


def format_workout(payload: Any) -> dict[str, Any]:
    data = payload if isinstance(payload, dict) else {}
    brief = format_workout_brief(data)
    steps: list[dict[str, Any]] = []
    segments = data.get("workoutSegments")
    if isinstance(segments, list):
        for segment in segments:
            if not isinstance(segment, dict):
                continue
            raw_steps = segment.get("workoutSteps")
            if isinstance(raw_steps, list):
                steps.extend(
                    _format_workout_step(step)
                    for step in raw_steps
                    if isinstance(step, dict)
                )
    brief["description"] = first_present(data, "description")
    brief["steps"] = steps
    return compact(brief)
