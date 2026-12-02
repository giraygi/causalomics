from sqlalchemy import inspect, text
from sqlalchemy.exc import ProgrammingError

from app import db


def test_init_db_migrates_existing_edge_lists_idempotently(monkeypatch):
    legacy_engine = db.make_engine("sqlite+pysqlite:///:memory:")
    with legacy_engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE edge_lists ("
                "id VARCHAR(36) PRIMARY KEY, "
                "name VARCHAR(200) NOT NULL, "
                "created_at DATETIME NOT NULL, "
                "n_edges INTEGER NOT NULL)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO edge_lists (id, name, created_at, n_edges) "
                "VALUES ('legacy', 'legacy', CURRENT_TIMESTAMP, 3)"
            )
        )

    monkeypatch.setattr(db, "engine", legacy_engine)
    db.init_db()
    db.init_db()

    columns = {column["name"] for column in inspect(legacy_engine).get_columns("edge_lists")}
    assert "analysis_id" in columns
    assert "n_unmapped" in columns
    with legacy_engine.connect() as connection:
        assert connection.scalar(
            text("SELECT n_unmapped FROM edge_lists WHERE id = 'legacy'")
        ) == 0
    indexes = {index["name"] for index in inspect(legacy_engine).get_indexes("edge_lists")}
    assert "ix_edge_lists_analysis_id" in indexes

    legacy_engine.dispose()


def test_add_column_if_missing_handles_concurrent_postgres_add(monkeypatch):
    class FakeEngine:
        def begin(self):
            return self

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def execute(self, *_args):
            raise ProgrammingError("ALTER TABLE", {}, Exception("duplicate column"))

    calls = 0

    class FakeInspector:
        def get_columns(self, _table):
            nonlocal calls
            calls += 1
            return [] if calls == 1 else [{"name": "method"}]

    monkeypatch.setattr(db, "engine", FakeEngine())
    monkeypatch.setattr(db, "inspect", lambda _engine: FakeInspector())

    db._add_column_if_missing("analyses", "method", "VARCHAR(20)")

    assert calls == 2
