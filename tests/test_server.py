"""Inicialização do servidor e tratamento de sessão ausente."""

from __future__ import annotations

import asyncio
from pathlib import Path

from garmin_connect_mcp.client import GarminConnectClient, set_client
from garmin_connect_mcp.server import SERVER_NAME, build_parser, create_server
from garmin_connect_mcp.tools.common import execute
from garmin_connect_mcp.tools.health import get_daily_summary

EXPECTED_TOOLS = {
    "list_activities",
    "get_activities_by_date",
    "get_activity_summary",
    "get_activity_splits",
    "get_activity_hr_zones",
    "get_activity_weather",
    "rename_activity",
    "get_daily_summary",
    "get_sleep",
    "get_hrv",
    "get_body_battery",
    "get_stress",
    "get_body_composition",
    "get_training_readiness",
    "get_training_status",
    "get_lactate_threshold",
    "get_personal_records",
    "get_race_predictions",
    "get_endurance_score",
    "list_gear",
    "list_workouts",
    "get_workout",
    "create_running_workout",
    "schedule_workout",
}


def test_server_registers_expected_tools() -> None:
    server = create_server()
    assert server.name == SERVER_NAME
    tools = asyncio.run(server.list_tools())
    names = {tool.name for tool in tools}
    assert names == EXPECTED_TOOLS


def test_entry_parser_accepts_version_flag() -> None:
    parser = build_parser()
    args = parser.parse_args([])
    assert args is not None
    listed = parser.parse_args(["--list-tools"])
    assert listed.list_tools is True


def test_missing_session_returns_actionable_error(tmp_path: Path) -> None:
    set_client(GarminConnectClient(token_dir=tmp_path))
    try:
        result = execute(lambda: get_daily_summary())
    finally:
        set_client(None)
    assert result["ok"] is False
    assert "garmin-connect-mcp-auth" in result["error"]
    assert "garmin-connect-mcp-auth" in result["next_step"]
