"""Cliente Garmin Connect com reuso de tokens e erros acionáveis."""

from __future__ import annotations

import logging
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

from garminconnect import (
    Garmin,
    GarminConnectAuthenticationError,
    GarminConnectConnectionError,
    GarminConnectTooManyRequestsError,
)

logger = logging.getLogger(__name__)

DEFAULT_TOKEN_DIR = "~/.garminconnect"
TOKEN_DIR_ENV = "GARMIN_TOKEN_DIR"
TOKEN_FILE_NAME = "garmin_tokens.json"
LEGACY_TOKEN_FILES = ("oauth1_token.json", "oauth2_token.json")
AUTH_COMMAND = "garmin-connect-mcp-auth"

GarminFactory = Callable[..., Any]


class GarminAuthError(RuntimeError):
    """Sessão ausente, expirada ou incompatível. O usuário precisa autenticar de novo."""


class GarminRequestError(RuntimeError):
    """Falha ao consultar ou alterar dados no Garmin Connect."""


def resolve_token_dir(token_dir: str | None = None) -> Path:
    """Resolve o diretório de tokens.

    Ordem: argumento explícito, ``GARMIN_TOKEN_DIR``, ``~/.garminconnect``.
    """
    raw = token_dir or os.environ.get(TOKEN_DIR_ENV) or DEFAULT_TOKEN_DIR
    return Path(raw).expanduser()


def token_file_path(token_dir: str | Path | None = None) -> Path:
    """Caminho do arquivo ``garmin_tokens.json`` usado pelo garminconnect atual."""
    directory = token_dir if isinstance(token_dir, Path) else resolve_token_dir(
        str(token_dir) if token_dir else None
    )
    return directory / TOKEN_FILE_NAME


def has_legacy_garth_tokens(token_dir: Path) -> bool:
    """Indica se só existem tokens antigos no formato garth."""
    if (token_dir / TOKEN_FILE_NAME).exists():
        return False
    return any((token_dir / name).exists() for name in LEGACY_TOKEN_FILES)


def missing_token_message(token_dir: Path) -> str:
    return (
        f"Nenhuma sessão válida do Garmin Connect foi encontrada em {token_dir}. "
        f"Execute `{AUTH_COMMAND}` para entrar e salvar os tokens."
    )


def legacy_token_message(token_dir: Path) -> str:
    return (
        f"Foram encontrados tokens antigos (oauth1_token.json / oauth2_token.json) em {token_dir}. "
        "Esse formato não pode ser convertido. "
        f"Execute `{AUTH_COMMAND}` uma vez para gerar {TOKEN_FILE_NAME}."
    )


def expired_token_message(token_dir: Path) -> str:
    return (
        f"A sessão do Garmin Connect em {token_dir} expirou ou foi recusada. "
        f"Execute `{AUTH_COMMAND}` para autenticar novamente."
    )


def restrict_token_permissions(token_dir: Path) -> None:
    """Aplica permissões restritivas no diretório (0700) e nos arquivos de token (0600)."""
    if token_dir.exists():
        token_dir.chmod(0o700)
    token_file = token_dir / TOKEN_FILE_NAME
    if token_file.exists() and not token_file.is_symlink():
        token_file.chmod(0o600)


class GarminConnectClient:
    """Carrega a sessão salva e expõe a API do garminconnect.

    O servidor MCP nunca pede e-mail ou senha. Se os tokens faltarem ou
    expirarem, a falha aponta para ``garmin-connect-mcp-auth``.
    """

    def __init__(
        self,
        token_dir: str | Path | None = None,
        garmin_factory: GarminFactory | None = None,
    ) -> None:
        if isinstance(token_dir, Path):
            self.token_dir = token_dir.expanduser()
        else:
            self.token_dir = resolve_token_dir(token_dir)
        self._garmin_factory = garmin_factory or Garmin
        self._api: Any | None = None

    @property
    def token_file(self) -> Path:
        return self.token_dir / TOKEN_FILE_NAME

    def connect(self) -> Any:
        """Autentica com os tokens salvos e devolve a instância Garmin."""
        if self._api is not None:
            return self._api

        if has_legacy_garth_tokens(self.token_dir):
            raise GarminAuthError(legacy_token_message(self.token_dir))
        if not self.token_file.exists():
            raise GarminAuthError(missing_token_message(self.token_dir))

        api = self._garmin_factory()
        try:
            api.login(str(self.token_dir))
        except GarminConnectAuthenticationError as exc:
            logger.info("Sessão Garmin recusada; nova autenticação é necessária.")
            raise GarminAuthError(expired_token_message(self.token_dir)) from exc
        except GarminConnectTooManyRequestsError as exc:
            raise GarminRequestError(
                "O Garmin Connect limitou as tentativas. Aguarde alguns minutos e tente de novo."
            ) from exc
        except GarminConnectConnectionError as exc:
            raise GarminRequestError(
                "Não foi possível conectar ao Garmin Connect. Verifique a rede e tente novamente."
            ) from exc
        except Exception as exc:
            logger.info("Falha ao restaurar a sessão Garmin.")
            raise GarminAuthError(expired_token_message(self.token_dir)) from exc

        restrict_token_permissions(self.token_dir)
        self._api = api
        return api

    def today(self) -> str:
        """Data de hoje no fuso do perfil Garmin, com fallback para a data local."""
        api = self.connect()
        today = getattr(api, "today", None)
        if callable(today):
            try:
                value = today()
                if hasattr(value, "isoformat"):
                    return value.isoformat()
                if isinstance(value, str) and value:
                    return value
            except Exception:
                logger.debug("Não foi possível ler a data do perfil Garmin.")
        from datetime import date

        return date.today().isoformat()

    def call(self, method_name: str, *args: Any, **kwargs: Any) -> Any:
        """Chama um método da API e traduz falhas de autenticação e rede."""
        api = self.connect()
        method = getattr(api, method_name, None)
        if not callable(method):
            raise GarminRequestError(f"A biblioteca garminconnect não expõe {method_name}.")
        try:
            return method(*args, **kwargs)
        except GarminConnectAuthenticationError as exc:
            self._api = None
            raise GarminAuthError(expired_token_message(self.token_dir)) from exc
        except GarminConnectTooManyRequestsError as exc:
            raise GarminRequestError(
                "O Garmin Connect limitou as consultas. Aguarde alguns minutos e tente de novo."
            ) from exc
        except GarminConnectConnectionError as exc:
            raise GarminRequestError(
                "Falha de comunicação com o Garmin Connect. Tente novamente em instantes."
            ) from exc


_CLIENT: GarminConnectClient | None = None


def get_client() -> GarminConnectClient:
    """Devolve o cliente compartilhado do processo."""
    global _CLIENT
    if _CLIENT is None:
        _CLIENT = GarminConnectClient()
    return _CLIENT


def set_client(client: GarminConnectClient | None) -> None:
    """Substitui o cliente compartilhado. Usado pelos testes."""
    global _CLIENT
    _CLIENT = client
