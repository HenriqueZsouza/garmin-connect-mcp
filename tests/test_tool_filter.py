"""Filtro de ferramentas por variáveis de ambiente."""

from __future__ import annotations

import asyncio

import pytest

from garmin_connect_mcp.server import create_server
from garmin_connect_mcp.tool_filter import parse_tool_names, select_tools


def test_parse_tool_names() -> None:
    assert parse_tool_names(None) is None
    assert parse_tool_names("  ") is None
    assert parse_tool_names("get_sleep, get_hrv") == {"get_sleep", "get_hrv"}


def test_select_tools_enabled_then_disabled() -> None:
    available = {"get_sleep", "get_hrv", "rename_activity"}
    selected, unknown = select_tools(
        available,
        enabled_raw="get_sleep,get_hrv,nao_existe",
        disabled_raw="get_hrv",
    )
    assert selected == {"get_sleep"}
    assert unknown == {"nao_existe"}


def test_server_honors_enabled_and_disabled_tools(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GARMIN_ENABLED_TOOLS", "get_sleep,get_hrv,get_daily_summary")
    monkeypatch.setenv("GARMIN_DISABLED_TOOLS", "get_hrv")
    server = create_server()
    names = {tool.name for tool in asyncio.run(server.list_tools())}
    assert names == {"get_sleep", "get_daily_summary"}


def test_server_rejects_empty_tool_selection(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GARMIN_ENABLED_TOOLS", "ferramenta_inexistente")
    with pytest.raises(RuntimeError, match="Nenhuma ferramenta"):
        create_server()
