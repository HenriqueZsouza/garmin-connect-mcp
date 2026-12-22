"""Execução segura e validação compartilhada pelas ferramentas."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from garmin_connect_mcp.client import GarminAuthError, GarminRequestError, get_client
from garmin_connect_mcp.dates import DateError

_SECRET_RE = re.compile(
    r"(?i)(password|passwd|token|secret|authorization|bearer)\s*[:=]\s*\S+"
)


class ToolInputError(ValueError):
    """Parâmetro inválido enviado à ferramenta."""


def public_error(exc: Exception) -> str:
    text = str(exc).strip() or exc.__class__.__name__
    text = _SECRET_RE.sub(r"\1=<redacted>", text)
    if len(text) > 400:
        text = text[:400] + "…"
    return text


def execute(operation: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    """Roda a operação e devolve um dicionário estável, inclusive em erro."""
    try:
        payload = operation()
    except GarminAuthError as exc:
        return {
            "ok": False,
            "error": str(exc),
            "next_step": "Execute garmin-connect-mcp-auth no terminal.",
        }
    except (GarminRequestError, DateError, ToolInputError, ValueError) as exc:
        return {"ok": False, "error": public_error(exc)}
    except Exception as exc:
        return {"ok": False, "error": public_error(exc)}

    if "ok" not in payload:
        payload = {"ok": True, **payload}
    return payload


def require_positive_int(value: int, field: str, *, maximum: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ToolInputError(f"{field} deve ser um inteiro positivo.")
    if maximum is not None and value > maximum:
        raise ToolInputError(f"{field} deve ser no máximo {maximum}.")
    return value


def require_non_negative_int(value: int, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ToolInputError(f"{field} deve ser um inteiro maior ou igual a zero.")
    return value


def clamp_limit(limit: int, *, default: int, maximum: int) -> int:
    if limit is None:
        return default
    require_positive_int(limit, "limit", maximum=maximum)
    return limit


def api() -> Any:
    return get_client()


def today() -> str:
    return get_client().today()
