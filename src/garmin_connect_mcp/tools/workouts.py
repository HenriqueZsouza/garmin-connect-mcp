"""Ferramentas de treinos estruturados de corrida."""

from __future__ import annotations

import re
from typing import Any

from garminconnect.workout import (
    ConditionType,
    HeartRateZoneTarget,
    PaceTarget,
    RepeatGroup,
    RunningWorkout,
    StepType,
    TargetType,
    WorkoutSegment,
    create_cooldown_step,
    create_distance_interval_step,
    create_interval_step,
    create_recovery_step,
    create_repeat_group,
    create_warmup_step,
    pace_to_mps,
)

from garmin_connect_mcp.dates import parse_date
from garmin_connect_mcp.formatters import format_workout, format_workout_list
from garmin_connect_mcp.tools.common import (
    ToolInputError,
    api,
    clamp_limit,
    require_positive_int,
)

_PACE_RE = re.compile(
    r"^\s*(\d{1,2}):([0-5]\d)\s*(?:-\s*(\d{1,2}):([0-5]\d)\s*)?(?:/km)?\s*$"
)

_STEP_ALIASES = {
    "warmup": "warmup",
    "aquecimento": "warmup",
    "interval": "interval",
    "run": "interval",
    "tiro": "interval",
    "recovery": "recovery",
    "recovery_jog": "recovery",
    "recuperacao": "recovery",
    "recuperação": "recovery",
    "rest": "rest",
    "descanso": "rest",
    "cooldown": "cooldown",
    "desaquecimento": "cooldown",
    "repeat": "repeat",
    "repetir": "repeat",
}


def list_workouts(limit: int = 20) -> dict[str, Any]:
    limit = clamp_limit(limit, default=20, maximum=50)
    payload = api().call("get_workouts", 0, limit)
    workouts = format_workout_list(payload)
    return {"count": len(workouts), "workouts": workouts}


def get_workout(workout_id: int) -> dict[str, Any]:
    workout_id = require_positive_int(workout_id, "workout_id")
    payload = api().call("get_workout_by_id", workout_id)
    if not isinstance(payload, dict):
        raise ToolInputError("O Garmin não devolveu este treino.")
    return {"workout": format_workout(payload)}


def create_running_workout(
    name: str,
    steps: list[dict[str, Any]],
    description: str | None = None,
) -> dict[str, Any]:
    workout = build_running_workout(name, steps, description)
    payload = api().call("upload_running_workout", workout)
    created = format_workout(payload) if isinstance(payload, dict) else {}
    workout_id = created.get("workout_id")
    if workout_id is None and isinstance(payload, dict):
        workout_id = payload.get("workoutId")
    return {
        "created": True,
        "workout_id": workout_id,
        "name": name.strip(),
        "estimated_duration_seconds": workout.estimatedDurationInSecs,
        "workout": created or {"name": name.strip(), "steps": steps},
    }


def schedule_workout(workout_id: int, date: str) -> dict[str, Any]:
    workout_id = require_positive_int(workout_id, "workout_id")
    day = parse_date(date, "date")
    payload = api().call("schedule_workout", workout_id, day)
    scheduled_id = None
    if isinstance(payload, dict):
        scheduled_id = payload.get("workoutScheduleId") or payload.get("scheduledWorkoutId")
    return {
        "scheduled": True,
        "workout_id": workout_id,
        "date": day,
        "scheduled_workout_id": scheduled_id,
    }


def build_running_workout(
    name: str,
    steps: list[dict[str, Any]],
    description: str | None = None,
) -> RunningWorkout:
    if not isinstance(name, str) or not name.strip():
        raise ToolInputError("name não pode ser vazio.")
    if not isinstance(steps, list) or not steps:
        raise ToolInputError("steps deve ser uma lista com pelo menos um passo.")

    built_steps, estimated = _build_steps(steps, start_order=1)
    clean_description = description.strip() if isinstance(description, str) else None
    return RunningWorkout(
        workoutName=name.strip(),
        description=clean_description or None,
        estimatedDurationInSecs=max(estimated, 1),
        workoutSegments=[
            WorkoutSegment(
                segmentOrder=1,
                sportType={
                    "sportTypeId": 1,
                    "sportTypeKey": "running",
                    "displayOrder": 1,
                },
                workoutSteps=built_steps,
            )
        ],
    )


def _build_steps(
    steps: list[dict[str, Any]],
    start_order: int,
) -> tuple[list[Any], int]:
    built: list[Any] = []
    estimated = 0
    order = start_order
    for index, raw in enumerate(steps, start=1):
        if not isinstance(raw, dict):
            raise ToolInputError(f"O passo {index} deve ser um objeto.")
        step, duration, order = _build_one_step(raw, order)
        built.append(step)
        estimated += duration
    return built, estimated


def _build_one_step(raw: dict[str, Any], order: int) -> tuple[Any, int, int]:
    kind = _normalize_type(raw.get("type"))
    if kind == "repeat":
        iterations = raw.get("iterations", raw.get("repeat"))
        if isinstance(iterations, bool) or not isinstance(iterations, int) or iterations < 1:
            raise ToolInputError("Um bloco repeat precisa de iterations >= 1.")
        children = raw.get("steps")
        if not isinstance(children, list) or not children:
            raise ToolInputError("Um bloco repeat precisa da lista steps.")
        child_steps, child_duration = _build_steps(children, start_order=order + 1)
        group = create_repeat_group(
            iterations,
            child_steps,
            order,
            skip_last_rest_step=raw.get("skip_last_rest_step"),
        )
        next_order = order + 1 + _count_steps(child_steps)
        return group, child_duration * iterations, next_order

    target = _target_from_step(raw)
    distance_m = _distance_meters(raw)
    duration_s = _duration_seconds(raw)

    if kind in {"warmup", "cooldown", "recovery", "rest"} and distance_m and not duration_s:
        # Aquecimento, recuperação e desaquecimento por distância usam o passo de intervalo
        # com o tipo Garmin correspondente, montado abaixo.
        step = _special_distance_step(kind, distance_m, order, target)
        estimate = _estimate_seconds(distance_m, raw) or 0
        return step, estimate, order + 1

    if distance_m and duration_s:
        raise ToolInputError("Informe duração ou distância, não as duas no mesmo passo.")
    if not distance_m and not duration_s:
        raise ToolInputError(
            "Cada passo precisa de duration_seconds, duration_minutes, distance_meters ou distance_km."
        )

    if kind == "warmup":
        if distance_m:
            raise ToolInputError("warmup por distância não pôde ser montado.")
        step = create_warmup_step(float(duration_s), order)
        _apply_target(step, target)
        return step, int(duration_s), order + 1
    if kind == "cooldown":
        step = create_cooldown_step(float(duration_s), order)
        _apply_target(step, target)
        return step, int(duration_s), order + 1
    if kind in {"recovery", "rest"}:
        step = create_recovery_step(float(duration_s), order)
        if kind == "rest":
            step.stepType = {
                "stepTypeId": StepType.REST,
                "stepTypeKey": "rest",
                "displayOrder": 5,
            }
        _apply_target(step, target)
        return step, int(duration_s), order + 1

    if distance_m:
        step = create_distance_interval_step(float(distance_m), order)
        _apply_target(step, target)
        estimate = _estimate_seconds(distance_m, raw) or 0
        return step, estimate, order + 1

    step = create_interval_step(float(duration_s), order)
    _apply_target(step, target)
    return step, int(duration_s), order + 1


def _special_distance_step(
    kind: str,
    distance_m: float,
    order: int,
    target: dict[str, Any] | None,
) -> Any:
    step = create_distance_interval_step(float(distance_m), order)
    type_map = {
        "warmup": (StepType.WARMUP, "warmup", 1),
        "cooldown": (StepType.COOLDOWN, "cooldown", 2),
        "recovery": (StepType.RECOVERY, "recovery", 4),
        "rest": (StepType.REST, "rest", 5),
    }
    step_type_id, key, display = type_map[kind]
    step.stepType = {
        "stepTypeId": step_type_id,
        "stepTypeKey": key,
        "displayOrder": display,
    }
    _apply_target(step, target)
    return step


def _normalize_type(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ToolInputError(
            "Cada passo precisa de type: warmup, interval, recovery, rest, cooldown ou repeat."
        )
    key = value.strip().lower()
    if key not in _STEP_ALIASES:
        raise ToolInputError(f"Tipo de passo desconhecido: {value}.")
    return _STEP_ALIASES[key]


def _duration_seconds(raw: dict[str, Any]) -> int | None:
    if raw.get("duration_seconds") is not None:
        return _positive_number(raw.get("duration_seconds"), "duration_seconds")
    if raw.get("duration_minutes") is not None:
        minutes = _positive_number(raw.get("duration_minutes"), "duration_minutes")
        return int(round(minutes * 60))
    if isinstance(raw.get("duration"), str) and ":" in raw["duration"]:
        return _clock_to_seconds(raw["duration"], "duration")
    return None


def _distance_meters(raw: dict[str, Any]) -> float | None:
    if raw.get("distance_meters") is not None:
        return float(_positive_number(raw.get("distance_meters"), "distance_meters"))
    if raw.get("distance_km") is not None:
        km = _positive_number(raw.get("distance_km"), "distance_km")
        return float(km) * 1000.0
    return None


def _positive_number(value: Any, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
        raise ToolInputError(f"{field} deve ser um número positivo.")
    return float(value)


def _clock_to_seconds(value: str, field: str) -> int:
    parts = value.strip().split(":")
    if len(parts) not in {2, 3} or not all(part.isdigit() for part in parts):
        raise ToolInputError(f"{field} deve usar MM:SS ou HH:MM:SS.")
    numbers = [int(part) for part in parts]
    if len(numbers) == 2:
        minutes, seconds = numbers
        hours = 0
    else:
        hours, minutes, seconds = numbers
    if minutes >= 60 or seconds >= 60:
        raise ToolInputError(f"{field} tem minutos ou segundos inválidos.")
    total = hours * 3600 + minutes * 60 + seconds
    if total <= 0:
        raise ToolInputError(f"{field} deve ser maior que zero.")
    return total


def _parse_pace(value: str) -> tuple[float, float]:
    match = _PACE_RE.match(value)
    if not match:
        raise ToolInputError("pace deve usar o formato M:SS/km ou M:SS-M:SS/km.")
    first = pace_to_mps(int(match.group(1)), int(match.group(2)), "km")
    if match.group(3) is None:
        # Faixa estreita em torno do ritmo pedido: 5 segundos por km.
        slower = _shift_pace(int(match.group(1)), int(match.group(2)), 5)
        faster = _shift_pace(int(match.group(1)), int(match.group(2)), -5)
        low = min(slower, faster, first)
        high = max(slower, faster, first)
        return low, high
    second = pace_to_mps(int(match.group(3)), int(match.group(4)), "km")
    # No Garmin, o limite inferior é a velocidade menor (ritmo mais lento).
    return min(first, second), max(first, second)


def _shift_pace(minutes: int, seconds: int, delta: int) -> float:
    total = max(minutes * 60 + seconds + delta, 1)
    return 1000.0 / total


def _target_from_step(raw: dict[str, Any]) -> dict[str, Any] | None:
    pace = raw.get("pace")
    hr_zone = raw.get("hr_zone")
    hr_min = raw.get("hr_min")
    hr_max = raw.get("hr_max")
    chosen = [item is not None for item in (pace, hr_zone, hr_min or hr_max)]
    if sum(chosen) > 1:
        raise ToolInputError("Use apenas um alvo por passo: pace, hr_zone ou hr_min/hr_max.")
    if pace is not None:
        if not isinstance(pace, str):
            raise ToolInputError("pace deve ser texto, por exemplo 5:10/km.")
        low, high = _parse_pace(pace)
        target = PaceTarget(lower_limit=low, upper_limit=high)
        return {
            "target_type": {
                "workoutTargetTypeId": TargetType.PACE_ZONE,
                "workoutTargetTypeKey": "pace.zone",
                "displayOrder": 1,
            },
            "target_value_one": target.lower_limit,
            "target_value_two": target.upper_limit,
            "zone_number": None,
        }
    if hr_zone is not None:
        if isinstance(hr_zone, bool) or not isinstance(hr_zone, int) or not 1 <= hr_zone <= 5:
            raise ToolInputError("hr_zone deve ser um inteiro de 1 a 5.")
        target = HeartRateZoneTarget(zone_number=hr_zone)
        return {
            "target_type": {
                "workoutTargetTypeId": TargetType.HEART_RATE_ZONE,
                "workoutTargetTypeKey": "heart.rate.zone",
                "displayOrder": 1,
            },
            "target_value_one": None,
            "target_value_two": None,
            "zone_number": target.zone_number,
        }
    if hr_min is not None or hr_max is not None:
        if hr_min is None or hr_max is None:
            raise ToolInputError("Informe hr_min e hr_max juntos.")
        low = _positive_number(hr_min, "hr_min")
        high = _positive_number(hr_max, "hr_max")
        if low > high:
            raise ToolInputError("hr_min deve ser menor ou igual a hr_max.")
        return {
            "target_type": {
                "workoutTargetTypeId": TargetType.HEART_RATE_ZONE,
                "workoutTargetTypeKey": "heart.rate.zone",
                "displayOrder": 1,
            },
            "target_value_one": low,
            "target_value_two": high,
            "zone_number": None,
        }
    return None


def _apply_target(step: Any, target: dict[str, Any] | None) -> None:
    if not target:
        return
    step.targetType = target["target_type"]
    step.targetValueOne = target["target_value_one"]
    step.targetValueTwo = target["target_value_two"]
    step.zoneNumber = target["zone_number"]


def _estimate_seconds(distance_m: float, raw: dict[str, Any]) -> int | None:
    pace = raw.get("pace")
    if not isinstance(pace, str):
        return None
    match = _PACE_RE.match(pace)
    if not match:
        return None
    seconds_per_km = int(match.group(1)) * 60 + int(match.group(2))
    if match.group(3) is not None:
        other = int(match.group(3)) * 60 + int(match.group(4))
        seconds_per_km = int(round((seconds_per_km + other) / 2))
    return int(round((distance_m / 1000.0) * seconds_per_km))


def _count_steps(steps: list[Any]) -> int:
    total = 0
    for step in steps:
        total += 1
        if isinstance(step, RepeatGroup):
            total += _count_steps(list(step.workoutSteps))
    return total


# Mantém as constantes de condição importadas visíveis para os testes de montagem.
TIME_CONDITION = ConditionType.TIME
DISTANCE_CONDITION = ConditionType.DISTANCE
