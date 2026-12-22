"""Filtro opcional das ferramentas expostas pelo servidor MCP."""

from __future__ import annotations

import logging
import os
from collections.abc import Iterable

logger = logging.getLogger(__name__)

ENABLED_ENV = "GARMIN_ENABLED_TOOLS"
DISABLED_ENV = "GARMIN_DISABLED_TOOLS"


def parse_tool_names(raw: str | None) -> set[str] | None:
    """Interpreta uma lista separada por vírgulas. Vazio significa 'não definido'."""
    if raw is None:
        return None
    names = {part.strip() for part in raw.split(",") if part.strip()}
    if not names:
        return None
    return names


def select_tools(
    available: Iterable[str],
    *,
    enabled_raw: str | None = None,
    disabled_raw: str | None = None,
) -> tuple[set[str], set[str]]:
    """Devolve as ferramentas que devem ficar ativas e os nomes desconhecidos.

    ``GARMIN_ENABLED_TOOLS`` restringe o conjunto. ``GARMIN_DISABLED_TOOLS``
    remove ferramentas desse conjunto. Se as duas variáveis existirem, a
    desativação vale depois da lista de habilitadas.
    """
    known = set(available)
    enabled = parse_tool_names(
        enabled_raw if enabled_raw is not None else os.environ.get(ENABLED_ENV)
    )
    disabled = parse_tool_names(
        disabled_raw if disabled_raw is not None else os.environ.get(DISABLED_ENV)
    ) or set()

    unknown = set()
    if enabled is not None:
        unknown |= enabled - known
        selected = enabled & known
    else:
        selected = set(known)
    unknown |= disabled - known
    selected -= disabled
    return selected, unknown


def apply_tool_filter(mcp: object) -> set[str]:
    """Remove do servidor as ferramentas que o usuário não quer expor."""
    manager = getattr(mcp, "_tool_manager")
    available = [tool.name for tool in manager.list_tools()]
    selected, unknown = select_tools(available)
    if unknown:
        logger.warning(
            "Ferramentas desconhecidas em %s/%s: %s",
            ENABLED_ENV,
            DISABLED_ENV,
            ", ".join(sorted(unknown)),
        )
    if not selected:
        raise RuntimeError(
            "Nenhuma ferramenta ficou ativa. Revise GARMIN_ENABLED_TOOLS e GARMIN_DISABLED_TOOLS."
        )
    remove_tool = getattr(mcp, "remove_tool")
    for name in available:
        if name not in selected:
            remove_tool(name)
    return selected
