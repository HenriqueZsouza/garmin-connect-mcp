"""CLI de autenticação: MFA, variáveis de ambiente, permissões e segredos."""

from __future__ import annotations

from pathlib import Path

import pytest

from garmin_connect_mcp.auth import login_and_save, run_auth
from garmin_connect_mcp.client import TOKEN_FILE_NAME


class LoginGarmin:
    instances: list["LoginGarmin"] = []

    def __init__(
        self,
        email: str | None = None,
        password: str | None = None,
        prompt_mfa=None,
        **_: object,
    ) -> None:
        self.email = email
        self.password = password
        self.prompt_mfa = prompt_mfa
        self.logged_in_with: str | None = None
        LoginGarmin.instances.append(self)

    def login(self, tokenstore: str | None = None) -> tuple[None, None]:
        if self.email and self.prompt_mfa:
            code = self.prompt_mfa()
            assert code == "123456"
        directory = Path(tokenstore or "")
        directory.mkdir(parents=True, exist_ok=True)
        token_file = directory / TOKEN_FILE_NAME
        token_file.write_text('{"di_token": "secret-token-value"}', encoding="utf-8")
        token_file.chmod(0o644)
        self.logged_in_with = tokenstore
        return None, None


def test_login_saves_tokens_with_restrictive_permissions(tmp_path: Path) -> None:
    LoginGarmin.instances.clear()
    prompts: list[str] = []

    def fake_input(prompt: str) -> str:
        prompts.append(prompt)
        return "123456"

    token_file = login_and_save(
        "atleta@example.com",
        "senha-secreta",
        tmp_path,
        garmin_factory=LoginGarmin,
        input_fn=fake_input,
    )
    assert token_file == tmp_path / TOKEN_FILE_NAME
    assert token_file.stat().st_mode & 0o777 == 0o600
    assert tmp_path.stat().st_mode & 0o777 == 0o700
    assert LoginGarmin.instances[0].password is None
    assert prompts == ["Código MFA: "]
    assert "senha-secreta" not in token_file.read_text(encoding="utf-8")


def test_auth_cli_never_prints_password_or_token(tmp_path: Path, capsys) -> None:
    LoginGarmin.instances.clear()
    answers = iter(["atleta@example.com", "123456"])

    def fake_input(prompt: str) -> str:
        return next(answers)

    def fake_secret(prompt: str) -> str:
        return "senha-secreta"

    code = run_auth(
        token_dir=str(tmp_path),
        force=True,
        input_fn=fake_input,
        secret_fn=fake_secret,
        garmin_factory=LoginGarmin,
        load_dotenv=False,
    )
    captured = capsys.readouterr()
    output = captured.out + captured.err
    assert code == 0
    assert "senha-secreta" not in output
    assert "secret-token-value" not in output
    assert "Tokens salvos" in captured.out
    assert (tmp_path / TOKEN_FILE_NAME).stat().st_mode & 0o777 == 0o600


def test_auth_uses_env_credentials_without_prompting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    LoginGarmin.instances.clear()
    monkeypatch.setenv("GARMIN_EMAIL", "outra.pessoa@example.com")
    monkeypatch.setenv("GARMIN_PASSWORD", "senha-do-ambiente")
    monkeypatch.setenv("GARMIN_MFA_CODE", "123456")

    def fail_input(prompt: str) -> str:
        raise AssertionError(f"não deveria perguntar: {prompt}")

    def fail_secret(prompt: str) -> str:
        raise AssertionError(f"não deveria perguntar: {prompt}")

    code = run_auth(
        token_dir=str(tmp_path),
        force=True,
        input_fn=fail_input,
        secret_fn=fail_secret,
        garmin_factory=LoginGarmin,
        load_dotenv=False,
    )
    captured = capsys.readouterr()
    output = captured.out + captured.err
    assert code == 0
    assert LoginGarmin.instances[0].email == "outra.pessoa@example.com"
    assert "senha-do-ambiente" not in output
    assert "outra.pessoa@example.com" not in output
    token_text = (tmp_path / TOKEN_FILE_NAME).read_text(encoding="utf-8")
    assert "senha-do-ambiente" not in token_text
    for path in tmp_path.rglob("*"):
        if path.is_file():
            assert "senha-do-ambiente" not in path.read_text(encoding="utf-8")
