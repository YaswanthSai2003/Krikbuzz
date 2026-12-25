"""Provide a common transaction interface for SQLite and pooled PostgreSQL."""

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

MIGRATIONS = Path(__file__).parent / "migrations"


class PostgresTransaction:
    def __init__(self, connection):
        self.connection = connection

    def execute(self, statement, params=()):
        # All application SQL uses positional markers and parameter binding.
        return self.connection.execute(statement.replace("?", "%s"), params)


class Database:
    def __init__(self, path=None):
        self.url = os.getenv("DATABASE_URL") if path is None else None
        self.pool = None
        self.path = Path(path or os.getenv("DATABASE_PATH", "data/krikbuzz.db"))
        if not self.url:
            self.path.parent.mkdir(exist_ok=True, parents=True)

    def close(self):
        if self.pool:
            self.pool.close()
            self.pool = None

    @contextmanager
    def conn(self, write=False):
        if self.url:
            with self.pool.connection(timeout=5) as db:
                with db.transaction():
                    if write:
                        # A single match has one commit order across processes. Acquire
                        # before reading the clock, the prediction window or event ID.
                        db.execute("SELECT pg_advisory_xact_lock(28472)")
                    else:
                        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
                    yield PostgresTransaction(db)
            return
        db = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def migrate(self, initial_state):
        if self.url and not self.pool:
            from psycopg.rows import dict_row
            from psycopg_pool import ConnectionPool

            self.pool = ConnectionPool(
                self.url,
                min_size=1,
                max_size=8,
                open=True,
                kwargs={"row_factory": dict_row, "connect_timeout": 5},
            )
            self.pool.wait(timeout=15)
        elif not self.url:
            db = sqlite3.connect(self.path)
            try:
                db.execute("PRAGMA journal_mode=WAL")
            finally:
                db.close()
        with self.conn(True) as tx:
            tx.execute("CREATE TABLE IF NOT EXISTS migrations (name TEXT PRIMARY KEY)")
            for file in sorted(MIGRATIONS.glob("*.sql")):
                if tx.execute("SELECT 1 FROM migrations WHERE name=?", (file.name,)).fetchone():
                    continue
                for statement in file.read_text(encoding="utf-8").split(";"):
                    if statement.strip():
                        tx.execute(statement)
                tx.execute("INSERT INTO migrations VALUES (?)", (file.name,))
            tx.execute(
                "INSERT INTO matches VALUES ('demo',?,0) ON CONFLICT DO NOTHING", (initial_state,)
            )
