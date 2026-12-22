"""Carregamento de tokens e erros de sessão."""

from __future__ import annotations

from pathlib import Path

import pytest
from garminconnect import GarminConnectAuthenticationError

from garmin_connect_mcp.client import (
    GarminAuthError,
    GarminConnectClient,
    resolve_token_dir,
)


class RecordingGarmin:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.login_path: str | None = None
        self.password = "should-not-be-used"

    def login(self, tokenstore: str | None = None) -> tuple[None, None]:
        self.login_path = tokenstore
        if self.error:
            raise self.error
        return None, None

    def today(self):
        from datetime import date

        return date(2026, 12, 22)


def test_resolve_token_dir_prefers_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("GARMIN_TOKEN_DIR", str(tmp_path / "custom"))
    assert resolve_token_dir() == tmp_path / "custom"
    monkeypatch.delenv("GARMIN_TOKEN_DIR")
    assert resolve_token_dir() == Path("~/.garminconnect").expanduser()


def test_missing_tokens_ask_for_auth(tmp_path: Path) -> None:
    client = GarminConnectClient(token_dir=tmp_path, garmin_factory=RecordingGarmin)
    with pytest.raises(GarminAuthError, match="garmin-connect-mcp-auth"):
        client.connect()


def test_legacy_garth_tokens_are_rejected(tmp_path: Path) -> None:
    (tmp_path / "oauth1_token.json").write_text("{}", encoding="utf-8")
    client = GarminConnectClient(token_dir=tmp_path, garmin_factory=RecordingGarmin)
    with pytest.raises(GarminAuthError, match="oauth1_token.json"):
        client.connect()


def test_existing_garmin_tokens_are_reused(tmp_path: Path) -> None:
    token_file = tmp_path / "garmin_tokens.json"
    token_file.write_text("{}", encoding="utf-8")
    token_file.chmod(0o644)
    created: list[RecordingGarmin] = []

    def factory() -> RecordingGarmin:
        api = RecordingGarmin()
        created.append(api)
        return api

    client = GarminConnectClient(token_dir=tmp_path, garmin_factory=factory)
    api = client.connect()
    assert api is created[0]
    assert created[0].login_path == str(tmp_path)
    assert token_file.stat().st_mode & 0o777 == 0o600
    assert tmp_path.stat().st_mode & 0o777 == 0o700
    # Segunda chamada reutiliza a mesma sessão em memória.
    assert client.connect() is api
    assert client.today() == "2026-12-22"


def test_expired_tokens_ask_for_auth(tmp_path: Path) -> None:
    (tmp_path / "garmin_tokens.json").write_text("{}", encoding="utf-8")

    def factory() -> RecordingGarmin:
        return RecordingGarmin(GarminConnectAuthenticationError("expired"))

    client = GarminConnectClient(token_dir=tmp_path, garmin_factory=factory)
    with pytest.raises(GarminAuthError, match="expirou"):
        client.connect()
