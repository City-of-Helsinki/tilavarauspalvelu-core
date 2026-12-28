from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from tests.plugins import (
    database_was_set_up_key,
    pytest_report_header,
    recreate_stale_test_database,
    save_test_database_schema_hash,
)

# ── Helpers ──


def create_worker_config(*, cache: dict[str, Any], create_db: bool) -> MagicMock:
    config = create_controller_config(cache=cache)
    config.option.create_db = create_db
    config.option.nomigrations = not create_db
    config.workerinput = {"workerid": "gw0"}
    return config


def create_controller_config(*, cache: dict[str, Any]) -> MagicMock:
    config = MagicMock(spec=pytest.Config)
    config.option = SimpleNamespace(reuse_db=True, create_db=False, nomigrations=True)
    config.pluginmanager = MagicMock()
    config.cache = MagicMock()
    config.cache.get.side_effect = cache.get
    config.cache.set.side_effect = cache.__setitem__
    config.stash = pytest.Stash()
    config.getoption.return_value = 1
    return config


def save_schema_hash(*, cache: dict[str, Any]) -> None:
    config = create_worker_config(cache=cache, create_db=True)
    config.stash[database_was_set_up_key] = True
    save_test_database_schema_hash(config, exitstatus=pytest.ExitCode.OK)


# ── Schema hash of each test database ──


@pytest.mark.parametrize("database_name", ["", "first"])
def test_recreate_stale_test_database__same_database_name(monkeypatch: pytest.MonkeyPatch, database_name: str) -> None:
    cache: dict[str, Any] = {}
    monkeypatch.setenv("TOX_PARALLEL_ENV", database_name)
    save_schema_hash(cache=cache)

    worker_config = create_worker_config(cache=cache, create_db=False)
    recreate_stale_test_database(worker_config)
    controller_config = create_controller_config(cache=cache)
    recreate_stale_test_database(controller_config)

    assert worker_config.option.create_db is False
    assert worker_config.option.nomigrations is True
    assert pytest_report_header(controller_config) == []


@pytest.mark.parametrize("saved_database_name", ["", "first"])
def test_recreate_stale_test_database__other_database_name(
    monkeypatch: pytest.MonkeyPatch, saved_database_name: str
) -> None:
    cache: dict[str, Any] = {}
    monkeypatch.setenv("TOX_PARALLEL_ENV", saved_database_name)
    save_schema_hash(cache=cache)

    monkeypatch.setenv("TOX_PARALLEL_ENV", "second")
    worker_config = create_worker_config(cache=cache, create_db=False)
    recreate_stale_test_database(worker_config)
    controller_config = create_controller_config(cache=cache)
    recreate_stale_test_database(controller_config)

    assert worker_config.option.create_db is True
    assert worker_config.option.nomigrations is False
    assert pytest_report_header(controller_config) == ["Test databases can be stale. Recreating them with migrations."]
