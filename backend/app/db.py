from collections.abc import Iterator

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import get_settings


class Base(DeclarativeBase):
    pass


def make_engine(url: str) -> Engine:
    if url.startswith("sqlite"):
        # In-memory SQLite for tests: one shared connection across threads.
        sqlite_engine = create_engine(
            url, connect_args={"check_same_thread": False}, poolclass=StaticPool
        )

        @event.listens_for(sqlite_engine, "connect")
        def enable_foreign_keys(connection, _record) -> None:
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        return sqlite_engine
    return create_engine(url, pool_pre_ping=True)


engine = make_engine(get_settings().database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def init_db() -> None:
    # Schema is created on startup. With more time: Alembic migrations.
    from app import models  # noqa: F401  (register tables)

    Base.metadata.create_all(engine)
    columns = {column["name"] for column in inspect(engine).get_columns("edge_lists")}
    if "analysis_id" not in columns:
        if_not_exists = "IF NOT EXISTS " if engine.dialect.name == "postgresql" else ""
        statement = (
            f"ALTER TABLE edge_lists ADD COLUMN {if_not_exists}analysis_id "
            "VARCHAR(36) REFERENCES analyses(id) ON DELETE CASCADE"
        )
        try:
            with engine.begin() as connection:
                connection.execute(text(statement))
        except OperationalError:
            columns = {
                column["name"] for column in inspect(engine).get_columns("edge_lists")
            }
            if "analysis_id" not in columns:
                raise
    _add_column_if_missing("analyses", "method", "VARCHAR(20) NOT NULL DEFAULT 'welch'")
    _add_column_if_missing("edge_lists", "n_unmapped", "INTEGER NOT NULL DEFAULT 0")
    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_edge_lists_analysis_id "
                "ON edge_lists (analysis_id)"
            )
        )


def _add_column_if_missing(table: str, column: str, ddl: str) -> None:
    """Minimal in-place schema upgrade for existing databases (until Alembic is added)."""
    if column in {c["name"] for c in inspect(engine).get_columns(table)}:
        return
    try:
        with engine.begin() as connection:
            connection.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
    except (OperationalError, ProgrammingError):  # another worker added it concurrently
        if column not in {c["name"] for c in inspect(engine).get_columns(table)}:
            raise


def get_session() -> Iterator[Session]:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
