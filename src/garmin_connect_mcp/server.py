"""Servidor MCP stdio do Garmin Connect."""

from __future__ import annotations

import argparse
import logging
import sys
from typing import Any

from mcp.server.fastmcp import FastMCP

from garmin_connect_mcp import __version__
from garmin_connect_mcp.envfile import SECRET_KEYS, load_env_file
from garmin_connect_mcp.tool_filter import apply_tool_filter
from garmin_connect_mcp.tools import activities, health, training, workouts
from garmin_connect_mcp.tools.common import execute

logger = logging.getLogger(__name__)

SERVER_NAME = "garmin-connect-mcp"
INSTRUCTIONS = (
    "Servidor MCP local para consultar Garmin Connect. "
    "Use as ferramentas para atividades, recuperação, status de treino e "
    "treinos estruturados de corrida. Datas usam YYYY-MM-DD. "
    "Se a sessão expirar, peça para executar garmin-connect-mcp-auth."
)


def _configure_logging() -> None:
    # O transporte stdio usa stdout para o protocolo. Logs vão para stderr.
    logging.basicConfig(
        level=logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
        stream=sys.stderr,
    )
    logging.getLogger("garminconnect").setLevel(logging.CRITICAL)


def create_server() -> FastMCP:
    """Cria o servidor, registra as ferramentas e aplica o filtro opcional."""
    mcp = FastMCP(SERVER_NAME, instructions=INSTRUCTIONS)
    _register_activity_tools(mcp)
    _register_health_tools(mcp)
    _register_training_tools(mcp)
    _register_workout_tools(mcp)
    apply_tool_filter(mcp)
    return mcp


def _register_activity_tools(mcp: FastMCP) -> None:
    @mcp.tool()
    def list_activities(limit: int = 10, start: int = 0) -> dict[str, Any]:
        """Lista as atividades mais recentes. limit padrão 10, start é o deslocamento."""
        return execute(lambda: activities.list_activities(limit, start))

    @mcp.tool()
    def get_activities_by_date(
        start_date: str,
        end_date: str,
        activity_type: str | None = None,
    ) -> dict[str, Any]:
        """Lista atividades entre duas datas YYYY-MM-DD. activity_type é opcional, por exemplo running."""
        return execute(
            lambda: activities.get_activities_by_date(start_date, end_date, activity_type)
        )

    @mcp.tool()
    def get_activity_summary(activity_id: int) -> dict[str, Any]:
        """Resumo de uma atividade: distância, duração, ritmo, FC, potência, cadência, elevação, efeito de treino e carga."""
        return execute(lambda: activities.get_activity_summary(activity_id))

    @mcp.tool()
    def get_activity_splits(activity_id: int) -> dict[str, Any]:
        """Parciais por km ou volta, com ritmo, frequência cardíaca e elevação."""
        return execute(lambda: activities.get_activity_splits(activity_id))

    @mcp.tool()
    def get_activity_hr_zones(activity_id: int) -> dict[str, Any]:
        """Tempo em cada zona de frequência cardíaca de uma atividade."""
        return execute(lambda: activities.get_activity_hr_zones(activity_id))

    @mcp.tool()
    def get_activity_weather(activity_id: int) -> dict[str, Any]:
        """Clima registrado durante a atividade."""
        return execute(lambda: activities.get_activity_weather(activity_id))

    @mcp.tool()
    def rename_activity(activity_id: int, name: str) -> dict[str, Any]:
        """Renomeia uma atividade no Garmin Connect."""
        return execute(lambda: activities.rename_activity(activity_id, name))


def _register_health_tools(mcp: FastMCP) -> None:
    @mcp.tool()
    def get_daily_summary(date: str | None = None) -> dict[str, Any]:
        """Resumo do dia: passos, FC de repouso, FC média/máxima, estresse, Body Battery e calorias. date padrão: hoje."""
        return execute(lambda: health.get_daily_summary(date))

    @mcp.tool()
    def get_sleep(date: str | None = None) -> dict[str, Any]:
        """Sono da noite: duração total, fases, pontuação e, se houver, HRV e respiração. date padrão: hoje."""
        return execute(lambda: health.get_sleep(date))

    @mcp.tool()
    def get_hrv(date: str | None = None) -> dict[str, Any]:
        """HRV noturna: média da noite, média semanal, faixa de base e status. date padrão: hoje."""
        return execute(lambda: health.get_hrv(date))

    @mcp.tool()
    def get_body_battery(
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict[str, Any]:
        """Body Battery por dia, com carga, descarga, mínimo e máximo. Sem datas, usa hoje."""
        return execute(lambda: health.get_body_battery(start_date, end_date))

    @mcp.tool()
    def get_stress(date: str | None = None) -> dict[str, Any]:
        """Estresse do dia: média, máximo e tempo em cada faixa. date padrão: hoje."""
        return execute(lambda: health.get_stress(date))

    @mcp.tool()
    def get_body_composition(
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict[str, Any]:
        """Composição corporal no intervalo: peso, IMC, gordura, água, músculo e osso. Sem datas, usa hoje."""
        return execute(lambda: health.get_body_composition(start_date, end_date))


def _register_training_tools(mcp: FastMCP) -> None:
    @mcp.tool()
    def get_training_readiness(date: str | None = None) -> dict[str, Any]:
        """Prontidão para treinar: pontuação, nível, sono, recuperação e carga aguda. date padrão: hoje."""
        return execute(lambda: training.get_training_readiness(date))

    @mcp.tool()
    def get_training_status(date: str | None = None) -> dict[str, Any]:
        """Status de treino, equilíbrio de carga e VO2 máx. date padrão: hoje."""
        return execute(lambda: training.get_training_status(date))

    @mcp.tool()
    def get_lactate_threshold() -> dict[str, Any]:
        """Limiar de lactato mais recente: FC, ritmo e potência, quando existirem."""
        return execute(training.get_lactate_threshold)

    @mcp.tool()
    def get_personal_records() -> dict[str, Any]:
        """Recordes pessoais, com tempos de corrida formatados quando o tipo for conhecido."""
        return execute(training.get_personal_records)

    @mcp.tool()
    def get_race_predictions() -> dict[str, Any]:
        """Previsões Garmin para 5 km, 10 km, meia maratona e maratona."""
        return execute(training.get_race_predictions)

    @mcp.tool()
    def get_endurance_score(date: str | None = None) -> dict[str, Any]:
        """Pontuação de endurance do dia. date padrão: hoje."""
        return execute(lambda: training.get_endurance_score(date))

    @mcp.tool()
    def list_gear() -> dict[str, Any]:
        """Tênis e bikes cadastrados, com distância acumulada quando disponível."""
        return execute(training.list_gear)


def _register_workout_tools(mcp: FastMCP) -> None:
    @mcp.tool()
    def list_workouts(limit: int = 20) -> dict[str, Any]:
        """Lista treinos salvos na biblioteca do Garmin Connect."""
        return execute(lambda: workouts.list_workouts(limit))

    @mcp.tool()
    def get_workout(workout_id: int) -> dict[str, Any]:
        """Detalha um treino, incluindo passos, repetições e alvos."""
        return execute(lambda: workouts.get_workout(workout_id))

    @mcp.tool()
    def create_running_workout(
        name: str,
        steps: list[dict[str, Any]],
        description: str | None = None,
    ) -> dict[str, Any]:
        """Cria um treino de corrida.

        Cada passo é um objeto com type warmup, interval, recovery, rest, cooldown ou repeat.
        Use duration_seconds, duration_minutes ou duration MM:SS; ou distance_meters / distance_km.
        Alvos opcionais: pace no formato 5:10/km ou 5:00-5:20/km, hr_zone de 1 a 5, ou hr_min e hr_max.
        Um repeat usa iterations e uma lista steps com os passos internos.
        """
        return execute(lambda: workouts.create_running_workout(name, steps, description))

    @mcp.tool()
    def schedule_workout(workout_id: int, date: str) -> dict[str, Any]:
        """Agenda um treino no calendário Garmin na data YYYY-MM-DD."""
        return execute(lambda: workouts.schedule_workout(workout_id, date))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="garmin-connect-mcp",
        description="Inicia o servidor MCP local do Garmin Connect via stdio.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"garmin-connect-mcp {__version__}",
    )
    parser.add_argument(
        "--list-tools",
        action="store_true",
        help="Lista as ferramentas ativas e encerra, sem iniciar o transporte stdio.",
    )
    return parser


def main(argv: list[str] | None = None) -> None:
    _configure_logging()
    # O servidor pode ler diretório de tokens e filtro de ferramentas do .env,
    # mas nunca carrega e-mail, senha ou código MFA.
    load_env_file(skip=SECRET_KEYS)
    args = build_parser().parse_args(argv)
    server = create_server()
    if args.list_tools:
        names = sorted(tool.name for tool in server._tool_manager.list_tools())
        for name in names:
            print(name)
        return
    server.run(transport="stdio")


# Instância importável para inspeção e testes.
mcp = create_server()
