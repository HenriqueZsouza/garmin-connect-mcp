"""Ferramentas de atividades."""

from __future__ import annotations

from typing import Any

from garmin_connect_mcp.dates import resolve_range
from garmin_connect_mcp.formatters import (
    format_activity_list,
    format_activity_splits,
    format_activity_summary,
    format_activity_weather,
    format_hr_zones,
)
from garmin_connect_mcp.tools.common import (
    ToolInputError,
    api,
    clamp_limit,
    require_non_negative_int,
    require_positive_int,
    today,
)


def list_activities(limit: int = 10, start: int = 0) -> dict[str, Any]:
    limit = clamp_limit(limit, default=10, maximum=50)
    start = require_non_negative_int(start, "start")
    payload = api().call("get_activities", start, limit)
    activities = format_activity_list(payload)
    return {"count": len(activities), "start": start, "activities": activities}


def get_activities_by_date(
    start_date: str,
    end_date: str,
    activity_type: str | None = None,
) -> dict[str, Any]:
    start, end = resolve_range(start_date, end_date, today())
    kwargs: dict[str, Any] = {}
    if activity_type:
        kwargs["activitytype"] = activity_type.strip()
    payload = api().call("get_activities_by_date", start, end, **kwargs)
    activities = format_activity_list(payload)
    return {
        "start_date": start,
        "end_date": end,
        "activity_type": activity_type,
        "count": len(activities),
        "activities": activities,
    }


def get_activity_summary(activity_id: int) -> dict[str, Any]:
    activity_id = require_positive_int(activity_id, "activity_id")
    payload = api().call("get_activity", activity_id)
    if not isinstance(payload, dict):
        raise ToolInputError("O Garmin não devolveu o resumo desta atividade.")
    return {"activity": format_activity_summary(payload)}


def get_activity_splits(activity_id: int) -> dict[str, Any]:
    activity_id = require_positive_int(activity_id, "activity_id")
    payload = api().call("get_activity_splits", activity_id)
    formatted = format_activity_splits(payload)
    if formatted["split_count"] == 0:
        laps = api().call("get_activity_laps", activity_id)
        formatted = format_activity_splits(laps)
    return {"activity_id": activity_id, **formatted}


def get_activity_hr_zones(activity_id: int) -> dict[str, Any]:
    activity_id = require_positive_int(activity_id, "activity_id")
    payload = api().call("get_activity_hr_in_timezones", activity_id)
    return {"activity_id": activity_id, **format_hr_zones(payload)}


def get_activity_weather(activity_id: int) -> dict[str, Any]:
    activity_id = require_positive_int(activity_id, "activity_id")
    payload = api().call("get_activity_weather", activity_id)
    return {"activity_id": activity_id, "weather": format_activity_weather(payload)}


def rename_activity(activity_id: int, name: str) -> dict[str, Any]:
    activity_id = require_positive_int(activity_id, "activity_id")
    if not isinstance(name, str) or not name.strip():
        raise ToolInputError("name não pode ser vazio.")
    clean_name = name.strip()
    if len(clean_name) > 120:
        raise ToolInputError("name deve ter no máximo 120 caracteres.")
    api().call("set_activity_name", activity_id, clean_name)
    return {"activity_id": activity_id, "name": clean_name, "renamed": True}
