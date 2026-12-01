from scripts.ensure_test_database import ensure_test_database


class FakeConnection:
    def __init__(self, existing: bool) -> None:
        self.existing = existing
        self.statements: list[tuple[str, object]] = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def execute(self, statement: str, parameters=None):
        self.statements.append((statement, parameters))
        if statement.startswith("SELECT"):
            return self
        return None

    def fetchone(self):
        return (1,) if self.existing else None


def test_creates_missing_test_database(monkeypatch) -> None:
    connection = FakeConnection(existing=False)
    monkeypatch.setattr(
        "scripts.ensure_test_database.psycopg.connect", lambda *args, **kwargs: connection
    )

    ensure_test_database()

    assert connection.statements[-1] == ('CREATE DATABASE "control_plane_test"', None)


def test_leaves_existing_test_database_intact(monkeypatch) -> None:
    connection = FakeConnection(existing=True)
    monkeypatch.setattr(
        "scripts.ensure_test_database.psycopg.connect", lambda *args, **kwargs: connection
    )

    ensure_test_database()

    assert len(connection.statements) == 1
