"""Fixtures compartilhadas: cliente Garmin falso, sem rede."""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest

from garmin_connect_mcp.client import GarminConnectClient, set_client


class FakeGarminApi:
    """API mínima com os métodos usados pelas ferramentas."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []
        self.responses: dict[str, Any] = {}

    def today(self) -> date:
        return date(2026, 12, 22)

    def login(self, tokenstore: str | None = None) -> tuple[None, None]:
        self.calls.append(("login", (tokenstore,), {}))
        return None, None

    def _record(self, name: str, *args: Any, **kwargs: Any) -> Any:
        self.calls.append((name, args, kwargs))
        if name not in self.responses:
            raise AssertionError(f"Resposta não configurada para {name}")
        value = self.responses[name]
        if callable(value):
            return value(*args, **kwargs)
        return value

    def get_activities(self, start: int = 0, limit: int = 20, activitytype: str | None = None) -> Any:
        return self._record("get_activities", start, limit, activitytype=activitytype)

    def get_activities_by_date(
        self,
        startdate: str,
        enddate: str | None = None,
        activitytype: str | None = None,
    ) -> Any:
        return self._record(
            "get_activities_by_date",
            startdate,
            enddate,
            activitytype=activitytype,
        )

    def get_activity(self, activity_id: int) -> Any:
        return self._record("get_activity", activity_id)

    def get_activity_splits(self, activity_id: int) -> Any:
        return self._record("get_activity_splits", activity_id)

    def get_activity_laps(self, activity_id: int) -> Any:
        return self._record("get_activity_laps", activity_id)

    def get_activity_hr_in_timezones(self, activity_id: int) -> Any:
        return self._record("get_activity_hr_in_timezones", activity_id)

    def get_activity_weather(self, activity_id: int) -> Any:
        return self._record("get_activity_weather", activity_id)

    def set_activity_name(self, activity_id: int, title: str) -> Any:
        return self._record("set_activity_name", activity_id, title)

    def get_user_summary(self, cdate: str) -> Any:
        return self._record("get_user_summary", cdate)

    def get_sleep_data(self, cdate: str) -> Any:
        return self._record("get_sleep_data", cdate)

    def get_hrv_data(self, cdate: str) -> Any:
        return self._record("get_hrv_data", cdate)

    def get_body_battery(self, startdate: str, enddate: str | None = None) -> Any:
        return self._record("get_body_battery", startdate, enddate)

    def get_stress_data(self, cdate: str) -> Any:
        return self._record("get_stress_data", cdate)

    def get_body_composition(self, startdate: str, enddate: str | None = None) -> Any:
        return self._record("get_body_composition", startdate, enddate)

    def get_training_readiness(self, cdate: str) -> Any:
        return self._record("get_training_readiness", cdate)

    def get_training_status(self, cdate: str) -> Any:
        return self._record("get_training_status", cdate)

    def get_lactate_threshold(self, latest: bool = True) -> Any:
        return self._record("get_lactate_threshold", latest=latest)

    def get_personal_record(self) -> Any:
        return self._record("get_personal_record")

    def get_race_predictions(self) -> Any:
        return self._record("get_race_predictions")

    def get_endurance_score(self, startdate: str) -> Any:
        return self._record("get_endurance_score", startdate)

    def get_gear_list(self, start: int = 0, limit: int = 20) -> Any:
        return self._record("get_gear_list", start, limit)

    def get_gear_stats(self, gear_uuid: str) -> Any:
        return self._record("get_gear_stats", gear_uuid)

    def get_workouts(self, start: int = 0, limit: int = 100) -> Any:
        return self._record("get_workouts", start, limit)

    def get_workout_by_id(self, workout_id: int) -> Any:
        return self._record("get_workout_by_id", workout_id)

    def upload_running_workout(self, workout: Any) -> Any:
        return self._record("upload_running_workout", workout)

    def schedule_workout(self, workout_id: int, date_str: str) -> Any:
        return self._record("schedule_workout", workout_id, date_str)


class FakeClient(GarminConnectClient):
    def __init__(self, api: FakeGarminApi) -> None:
        super().__init__(token_dir="/tmp/unused-garmin-tokens")
        self._fake_api = api

    def connect(self) -> FakeGarminApi:
        return self._fake_api

    def today(self) -> str:
        return "2026-12-22"

    def call(self, method_name: str, *args: Any, **kwargs: Any) -> Any:
        method = getattr(self._fake_api, method_name)
        return method(*args, **kwargs)


@pytest.fixture
def fake_api() -> FakeGarminApi:
    return FakeGarminApi()


@pytest.fixture
def fake_client(fake_api: FakeGarminApi) -> FakeClient:
    client = FakeClient(fake_api)
    set_client(client)
    yield client
    set_client(None)
