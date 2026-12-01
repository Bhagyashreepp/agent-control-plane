import psycopg

ADMIN_DATABASE_URL = "postgresql://control_plane:local-development-only@localhost:5432/postgres"
TEST_DATABASE_NAME = "control_plane_test"


def ensure_test_database() -> None:
    with psycopg.connect(ADMIN_DATABASE_URL, autocommit=True) as connection:
        exists = connection.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (TEST_DATABASE_NAME,)
        ).fetchone()
        if exists is None:
            connection.execute(f'CREATE DATABASE "{TEST_DATABASE_NAME}"')


if __name__ == "__main__":
    ensure_test_database()
