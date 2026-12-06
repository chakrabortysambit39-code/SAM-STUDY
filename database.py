"""Database adapters for SAM-STUDY.

SQLite remains the simple local-development default. Set DATABASE_URL to a
PostgreSQL connection string (for example, Neon) for durable hosted storage.
"""
from pathlib import Path
import sqlite3


class PostgresConnection:
    """Small adapter for the SQLite-style execute API used by the app."""

    def __init__(self, connection):
        self.connection = connection

    @staticmethod
    def _sql(statement):
        statement = statement.strip().rstrip(";")
        ignore_insert = statement.upper().startswith("INSERT OR IGNORE INTO")
        if ignore_insert:
            statement = statement.replace("INSERT OR IGNORE INTO", "INSERT INTO", 1)
            statement += " ON CONFLICT DO NOTHING"
        statement = statement.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "BIGSERIAL PRIMARY KEY")
        return statement.replace("?", "%s")

    def execute(self, statement, parameters=None):
        cursor = self.connection.cursor()
        cursor.execute(self._sql(statement), parameters or ())
        return cursor

    def executemany(self, statement, parameter_rows):
        cursor = self.connection.cursor()
        cursor.executemany(self._sql(statement), parameter_rows)
        return cursor

    def executescript(self, script):
        # The application's schema scripts contain ordinary CREATE TABLE /
        # CREATE INDEX statements separated by semicolons, not procedural SQL.
        for statement in script.split(";"):
            if statement.strip():
                self.execute(statement)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        try:
            if exc_type is None:
                self.connection.commit()
            else:
                self.connection.rollback()
        finally:
            self.connection.close()
        return False


def connect_database(database_url, sqlite_path):
    """Return a context-managed PostgreSQL or SQLite connection."""
    if database_url:
        import psycopg
        from psycopg.rows import dict_row

        connection = psycopg.connect(
            database_url,
            row_factory=dict_row,
            connect_timeout=10,
            prepare_threshold=None,
        )
        return PostgresConnection(connection)

    path = Path(sqlite_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection
