"""Ferramentas de treino e desempenho."""

from __future__ import annotations

from typing import Any

from garmin_connect_mcp.dates import resolve_date
from garmin_connect_mcp.formatters import (
    format_endurance_score,
    format_gear_item,
    format_lactate_threshold,
    format_personal_records,
    format_race_predictions,
    format_training_readiness,
    format_training_status,
)
from garmin_connect_mcp.tools.common import api, today


def get_training_readiness(date: str | None = None) -> dict[str, Any]:
    day = resolve_date(date, today())
    payload = api().call("get_training_readiness", day)
    return {"readiness": format_training_readiness(payload, day)}


def get_training_status(date: str | None = None) -> dict[str, Any]:
    day = resolve_date(date, today())
    payload = api().call("get_training_status", day)
    return {"training_status": format_training_status(payload, day)}


def get_lactate_threshold() -> dict[str, Any]:
    payload = api().call("get_lactate_threshold", latest=True)
    return {"lactate_threshold": format_lactate_threshold(payload)}


def get_personal_records() -> dict[str, Any]:
    payload = api().call("get_personal_record")
    return format_personal_records(payload)


def get_race_predictions() -> dict[str, Any]:
    payload = api().call("get_race_predictions")
    return {"predictions": format_race_predictions(payload)}


def get_endurance_score(date: str | None = None) -> dict[str, Any]:
    day = resolve_date(date, today())
    payload = api().call("get_endurance_score", day)
    return {"endurance": format_endurance_score(payload, day)}


def list_gear() -> dict[str, Any]:
    client = api()
    payload = client.call("get_gear_list", 0, 50)
    items = payload if isinstance(payload, list) else []
    gear = []
    for item in items:
        if not isinstance(item, dict):
            continue
        stats: dict[str, Any] = {}
        uuid = item.get("uuid") or item.get("gearUUID")
        if isinstance(uuid, str) and uuid:
            try:
                raw_stats = client.call("get_gear_stats", uuid)
                if isinstance(raw_stats, dict):
                    stats = raw_stats
            except Exception:
                stats = {}
        gear.append(format_gear_item(item, stats))
    return {"count": len(gear), "gear": gear}
