"""Login interativo e geração de tokens para o servidor MCP."""

from __future__ import annotations

import argparse
import getpass
import logging
import os
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from garminconnect import (
    Garmin,
    GarminConnectAuthenticationError,
    GarminConnectConnectionError,
    GarminConnectTooManyRequestsError,
)

from garmin_connect_mcp.client import (
    TOKEN_FILE_NAME,
    resolve_token_dir,
    restrict_token_permissions,
)
from garmin_connect_mcp.envfile import load_env_file

logger = logging.getLogger(__name__)

InputFn = Callable[[str], str]
SecretFn = Callable[[str], str]
GarminFactory = Callable[..., Any]


def _configure_logging() -> None:
    logging.basicConfig(
        level=logging.WARNING,
        format="%(levelname)s %(message)s",
        stream=sys.stderr,
    )
    logging.getLogger("garminconnect").setLevel(logging.CRITICAL)
    logging.getLogger("garmin_connect_mcp").setLevel(logging.WARNING)


def _prompt_mfa(input_fn: InputFn) -> Callable[[], str]:
    def _read() -> str:
        env_code = os.environ.get("GARMIN_MFA_CODE", "").strip()
        if env_code:
            return env_code
        return input_fn("Código MFA: ").strip()

    return _read


def login_and_save(
    email: str,
    password: str,
    token_dir: Path,
    *,
    garmin_factory: GarminFactory | None = None,
    input_fn: InputFn | None = None,
) -> Path:
    """Autentica e grava somente os tokens OAuth. A senha não é persistida."""
    factory = garmin_factory or Garmin
    reader = input_fn or input
    token_dir.mkdir(parents=True, exist_ok=True)
    token_dir.chmod(0o700)

    api = factory(
        email=email,
        password=password,
        prompt_mfa=_prompt_mfa(reader),
    )
    try:
        api.login(str(token_dir))
    finally:
        if hasattr(api, "password"):
            api.password = None

    restrict_token_permissions(token_dir)
    token_file = token_dir / TOKEN_FILE_NAME
    if not token_file.exists():
        raise GarminConnectAuthenticationError(
            "O login terminou, mas o arquivo de tokens não foi gravado."
        )
    token_file.chmod(0o600)
    _assert_password_not_persisted(token_dir, password)
    return token_file


def _assert_password_not_persisted(token_dir: Path, password: str) -> None:
    """Garante que a senha em texto puro não foi gravada no diretório de tokens."""
    if not password:
        return
    needle = password.encode("utf-8")
    for path in token_dir.rglob("*"):
        if not path.is_file() or path.is_symlink():
            continue
        try:
            content = path.read_bytes()
        except OSError:
            continue
        if needle in content:
            path.unlink(missing_ok=True)
            raise GarminConnectAuthenticationError(
                "A autenticação foi interrompida porque um arquivo local continha a senha."
            )


def session_is_valid(
    token_dir: Path,
    *,
    garmin_factory: GarminFactory | None = None,
) -> bool:
    """Tenta reutilizar tokens já salvos, sem pedir credenciais."""
    token_file = token_dir / TOKEN_FILE_NAME
    if not token_file.exists():
        return False
    factory = garmin_factory or Garmin
    api = factory()
    try:
        api.login(str(token_dir))
    except Exception:
        return False
    restrict_token_permissions(token_dir)
    return True


def _credentials_from_env_or_prompt(
    reader: InputFn,
    secret: SecretFn,
    stdout: Any,
) -> tuple[str, str]:
    email = os.environ.get("GARMIN_EMAIL", "").strip()
    password = os.environ.get("GARMIN_PASSWORD", "")

    if email:
        print("Usando o e-mail definido em GARMIN_EMAIL.", file=stdout)
    else:
        email = reader("E-mail da conta Garmin: ").strip()

    if password:
        print("Usando a senha definida em GARMIN_PASSWORD. Ela não será gravada.", file=stdout)
    else:
        password = secret("Senha: ")

    return email, password


def run_auth(
    *,
    token_dir: str | None = None,
    force: bool = False,
    input_fn: InputFn | None = None,
    secret_fn: SecretFn | None = None,
    garmin_factory: GarminFactory | None = None,
    stdout: Any = None,
    stderr: Any = None,
    load_dotenv: bool = True,
) -> int:
    """Fluxo de autenticação. Retorna código de saída."""
    if load_dotenv:
        load_env_file()

    out = stdout or sys.stdout
    err = stderr or sys.stderr
    reader = input_fn or input
    secret = secret_fn or getpass.getpass
    directory = resolve_token_dir(token_dir)

    print(f"Diretório de tokens: {directory}", file=out)

    if not force and session_is_valid(directory, garmin_factory=garmin_factory):
        print("Sessão existente reutilizada. Nenhuma nova autenticação foi necessária.", file=out)
        return 0

    password = ""
    try:
        email, password = _credentials_from_env_or_prompt(reader, secret, out)
    except (EOFError, KeyboardInterrupt):
        print("Autenticação cancelada.", file=err)
        return 1

    if not email or not password:
        print("E-mail e senha são obrigatórios.", file=err)
        return 1

    try:
        token_file = login_and_save(
            email,
            password,
            directory,
            garmin_factory=garmin_factory,
            input_fn=reader,
        )
    except GarminConnectTooManyRequestsError:
        print("O Garmin Connect limitou as tentativas. Aguarde e tente novamente.", file=err)
        return 1
    except GarminConnectAuthenticationError:
        print("Não foi possível autenticar. Confira e-mail, senha e código MFA.", file=err)
        return 1
    except GarminConnectConnectionError:
        print("Falha de conexão com o Garmin Connect. Tente novamente.", file=err)
        return 1
    except (EOFError, KeyboardInterrupt):
        print("Autenticação cancelada. Se a conta pede MFA, informe o código no terminal.", file=err)
        return 1
    finally:
        password = ""

    print(f"Tokens salvos em {token_file} com permissão 0600.", file=out)
    print("A senha não foi gravada. O servidor usa apenas os tokens OAuth.", file=out)
    print("Agora você pode iniciar o servidor com garmin-connect-mcp.", file=out)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="garmin-connect-mcp-auth",
        description=(
            "Entra na conta Garmin Connect, conclui o MFA se necessário "
            "e salva os tokens para o servidor MCP."
        ),
    )
    parser.add_argument(
        "--token-dir",
        default=None,
        help="Diretório dos tokens. Padrão: GARMIN_TOKEN_DIR ou ~/.garminconnect.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Ignora uma sessão já válida e pede login novamente.",
    )
    return parser


def main(argv: list[str] | None = None) -> None:
    _configure_logging()
    args = build_parser().parse_args(argv)
    raise SystemExit(run_auth(token_dir=args.token_dir, force=args.force))
