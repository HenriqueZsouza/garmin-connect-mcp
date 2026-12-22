"""Leitura opcional do arquivo .env."""

from __future__ import annotations

from pathlib import Path

import pytest

from garmin_connect_mcp.envfile import SECRET_KEYS, load_env_file


def test_load_env_file_sets_missing_keys_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_path = tmp_path / ".env"
    env_path.write_text(
        "\n".join(
            [
                "# comentário",
                "GARMIN_TOKEN_DIR=/tmp/tokens-exemplo",
                'GARMIN_ENABLED_TOOLS="get_sleep,get_hrv"',
                "GARMIN_PASSWORD=nao-deve-entrar",
            ]
        ),
        encoding="utf-8",
    )
    monkeypatch.delenv("GARMIN_TOKEN_DIR", raising=False)
    monkeypatch.setenv("GARMIN_ENABLED_TOOLS", "ja-definido")
    monkeypatch.delenv("GARMIN_PASSWORD", raising=False)

    load_env_file(env_path, skip=SECRET_KEYS)

    import os

    assert os.environ["GARMIN_TOKEN_DIR"] == "/tmp/tokens-exemplo"
    assert os.environ["GARMIN_ENABLED_TOOLS"] == "ja-definido"
    assert "GARMIN_PASSWORD" not in os.environ
