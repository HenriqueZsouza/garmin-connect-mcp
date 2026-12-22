"""Ferramentas de saúde e recuperação."""

from __future__ import annotations

from typing import Any

from garmin_connect_mcp.dates import resolve_date, resolve_range
from garmin_connect_mcp.formatters import (
    format_body_battery,
    format_body_composition,
    format_daily_summary,
    format_hrv,
    format_sleep,
    format_stress,
)
from garmin_connect_mcp.tools.common import api, today


def get_daily_summary(date: str | None = None) -> dict[str, Any]:
    day = resolve_date(date, today())
    payload = api().call("get_user_summary", day)
    return {"summary": format_daily_summary(payload, day)}


def get_sleep(date: str | None = None) -> dict[str, Any]:
    day = resolve_date(date, today())
    payload = api().call("get_sleep_data", day)
    return {"sleep": format_sleep(payload, day)}


def get_hrv(date: str | None = None) -> dict[str, Any]:
    day = resolve_date(date, today())
    payload = api().call("get_hrv_data", day)
    if payload is None:
        return {"hrv": {"date": day, "available": False}}
    return {"hrv": format_hrv(payload, day)}


def get_body_battery(
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict[str, Any]:
    start, end = resolve_range(start_date, end_date, today())
    payload = api().call("get_body_battery", start, end)
    formatted = format_body_battery(payload)
    return {"start_date": start, "end_date": end, **formatted}


def get_stress(date: str | None = None) -> dict[str, Any]:
    day = resolve_date(date, today())
    payload = api().call("get_stress_data", day)
    return {"stress": format_stress(payload, day)}


def get_body_composition(
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict[str, Any]:
    start, end = resolve_range(start_date, end_date, today())
    payload = api().call("get_body_composition", start, end)
    formatted = format_body_composition(payload)
    return {"start_date": start, "end_date": end, **formatted}
