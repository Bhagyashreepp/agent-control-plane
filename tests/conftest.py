import os

TEST_DATABASE_URL = (
    "postgresql+psycopg://control_plane:local-development-only@localhost:5432/control_plane_test"
)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL

import psycopg  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402


def pytest_sessionstart(session) -> None:
    with psycopg.connect(
        "postgresql://control_plane:local-development-only@localhost:5432/postgres",
        autocommit=True,
    ) as connection:
        exists = connection.execute(
            "SELECT 1 FROM pg_database WHERE datname = 'control_plane_test'"
        ).fetchone()
        if exists is None:
            connection.execute("CREATE DATABASE control_plane_test")
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", TEST_DATABASE_URL)
    command.upgrade(config, "head")
    from scripts.seed import seed

    seed()
