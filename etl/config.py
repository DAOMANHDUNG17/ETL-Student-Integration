from contextlib import suppress
from pathlib import Path

import mysql.connector
from dotenv import dotenv_values


def connect_source():
    env_path = Path(__file__).resolve().parents[1] / ".env"
    settings = dotenv_values(env_path)

    required = (
        "SOURCE_DB_HOST",
        "SOURCE_DB_PORT",
        "SOURCE_DB_NAME",
        "SOURCE_DB_USER",
        "SOURCE_DB_PASSWORD",
    )
    missing = [key for key in required if not settings.get(key)]
    if missing:
        raise ValueError("Thieu cau hinh trong .env: " + ", ".join(missing))

    connection = mysql.connector.connect(
        host=settings["SOURCE_DB_HOST"],
        port=int(settings["SOURCE_DB_PORT"]),
        database=settings["SOURCE_DB_NAME"],
        user=settings["SOURCE_DB_USER"],
        password=settings["SOURCE_DB_PASSWORD"],
        connection_timeout=5,
    )
    try:
        with connection.cursor() as cursor:
            cursor.execute("SET SESSION TRANSACTION READ ONLY")
    except Exception:
        with suppress(mysql.connector.Error):
            connection.close()
        raise
    return connection
