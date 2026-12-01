import os

TEST_DATABASE_URL = (
    "postgresql+psycopg://control_plane:local-development-only@localhost:5432/control_plane_test"
)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402

from scripts.ensure_test_database import ensure_test_database  # noqa: E402


def pytest_sessionstart(session) -> None:
    ensure_test_database()
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", TEST_DATABASE_URL)
    command.upgrade(config, "head")
    from scripts.seed import seed

    seed()
