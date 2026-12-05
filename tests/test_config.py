from unittest.mock import MagicMock, Mock

import pytest

from etl import config
from etl.extract import extract


@pytest.fixture
def settings(monkeypatch):
    values = {
        "SOURCE_DB_HOST": "127.0.0.1",
        "SOURCE_DB_PORT": "3306",
        "SOURCE_DB_NAME": "finance_src",
        "SOURCE_DB_USER": "test_reader",
        "SOURCE_DB_PASSWORD": "placeholder",
    }
    monkeypatch.setattr(config, "dotenv_values", lambda _: values)
    return values


def test_connect_source_sets_read_only_session(settings, monkeypatch):
    connection = MagicMock()
    monkeypatch.setattr(config.mysql.connector, "connect", Mock(return_value=connection))
    cursor = connection.cursor.return_value.__enter__.return_value

    assert config.connect_source() is connection

    cursor.execute.assert_called_once_with("SET SESSION TRANSACTION READ ONLY")
    connection.cursor.return_value.__exit__.assert_called_once()


def test_connect_source_names_missing_setting(settings, monkeypatch):
    del settings["SOURCE_DB_HOST"]
    connect = Mock()
    monkeypatch.setattr(config.mysql.connector, "connect", connect)

    with pytest.raises(ValueError, match="SOURCE_DB_HOST"):
        config.connect_source()

    connect.assert_not_called()


def test_connection_error_propagates_before_extract(settings, monkeypatch, tmp_path):
    error = config.mysql.connector.Error("Connection unavailable")
    monkeypatch.setattr(config.mysql.connector, "connect", Mock(side_effect=error))
    run_dir = tmp_path / "run"

    with pytest.raises(config.mysql.connector.Error) as failure:
        with config.connect_source() as connection:
            extract(tmp_path / "students.csv", connection, run_dir)

    assert failure.value is error
    assert not run_dir.exists()


def test_connect_source_closes_connection_if_session_setup_fails(settings, monkeypatch):
    connection = MagicMock()
    monkeypatch.setattr(config.mysql.connector, "connect", Mock(return_value=connection))
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.execute.side_effect = config.mysql.connector.Error("Cannot set read-only mode")

    with pytest.raises(config.mysql.connector.Error, match="Cannot set read-only mode"):
        config.connect_source()

    connection.close.assert_called_once_with()
