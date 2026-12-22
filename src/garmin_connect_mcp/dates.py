"""Validação de datas no formato YYYY-MM-DD."""

from __future__ import annotations

import re
from datetime import date

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class DateError(ValueError):
    """Data ausente ou fora do formato YYYY-MM-DD."""


def parse_date(value: str, field: str = "date") -> str:
    """Valida e devolve uma data YYYY-MM-DD."""
    if not isinstance(value, str) or not _DATE_RE.match(value):
        raise DateError(f"{field} deve estar no formato YYYY-MM-DD.")
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise DateError(f"{field} não é uma data válida.") from exc
    return value


def resolve_date(value: str | None, today: str, field: str = "date") -> str:
    """Usa ``today`` quando a data não foi informada."""
    if value is None or value == "":
        return parse_date(today, "today")
    return parse_date(value, field)


def resolve_range(
    start_date: str | None,
    end_date: str | None,
    today: str,
) -> tuple[str, str]:
    """Resolve um intervalo inclusivo. Sem datas, usa o dia de hoje."""
    start = resolve_date(start_date, today, "start_date")
    end = resolve_date(end_date, start if start_date else today, "end_date")
    if end < start:
        raise DateError("end_date deve ser igual ou posterior a start_date.")
    return start, end
