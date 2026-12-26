import hashlib
import json
import os
import sqlite3
import time
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from csv_analyzer.domain.access_control import UserPrincipal, UserRole


class SecurityStoreError(Exception):
    """Raised when local account or audit storage fails."""


class InitialSetupAlreadyComplete(Exception):
    """Raised when initial account setup has already been completed."""


@dataclass(frozen=True)
class StoredUser:
    username: str
    role: UserRole
    password_hash: str


@dataclass(frozen=True)
class AuditEvent:
    event_id: int
    occurred_at: str
    username: str | None
    role: str | None
    action: str
    outcome: str
    details: dict[str, object]


class SecurityRepository:
    def __init__(self, database_path: str | Path) -> None:
        self.database_path = Path(database_path).expanduser()
        try:
            self.database_path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            raise SecurityStoreError(
                f"Could not create local security database directory "
                f"'{self.database_path.parent}': {error}"
            ) from error
        self._initialize()

    def _initialize(self) -> None:
        with self._connection() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    username TEXT PRIMARY KEY COLLATE NOCASE,
                    role TEXT NOT NULL CHECK (
                        role IN ('operator', 'maintainer', 'reviewer')
                    ),
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash TEXT PRIMARY KEY,
                    username TEXT NOT NULL COLLATE NOCASE
                        REFERENCES users(username),
                    expires_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS audit_events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    occurred_at TEXT NOT NULL,
                    username TEXT,
                    role TEXT,
                    action TEXT NOT NULL,
                    outcome TEXT NOT NULL CHECK (
                        outcome IN ('success', 'denied', 'failed')
                    ),
                    details_json TEXT NOT NULL
                );
                CREATE TRIGGER IF NOT EXISTS audit_events_no_update
                BEFORE UPDATE ON audit_events
                BEGIN
                    SELECT RAISE(ABORT, 'audit events are immutable');
                END;
                CREATE TRIGGER IF NOT EXISTS audit_events_no_delete
                BEFORE DELETE ON audit_events
                BEGIN
                    SELECT RAISE(ABORT, 'audit events are immutable');
                END;
                """
            )

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection: sqlite3.Connection | None = None
        try:
            connection = sqlite3.connect(self.database_path, timeout=10)
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            yield connection
            connection.commit()
        except sqlite3.Error as error:
            if connection is not None:
                connection.rollback()
            raise SecurityStoreError(
                f"Local security database operation failed: {error}"
            ) from error
        finally:
            if connection is not None:
                connection.close()

    def user_count(self) -> int:
        with self._connection() as connection:
            row = connection.execute("SELECT COUNT(*) AS count FROM users").fetchone()
            return int(row["count"])

    def get_user(self, username: str) -> StoredUser | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT username, role, password_hash FROM users WHERE username = ?",
                (username,),
            ).fetchone()
        if row is None:
            return None
        return StoredUser(
            username=row["username"],
            role=UserRole(row["role"]),
            password_hash=row["password_hash"],
        )

    def create_initial_maintainer(
        self,
        username: str,
        password_hash: str,
    ) -> None:
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute("SELECT COUNT(*) AS count FROM users").fetchone()
            if row["count"]:
                raise InitialSetupAlreadyComplete(
                    "Initial setup has already been completed."
                )
            connection.execute(
                "INSERT INTO users (username, role, password_hash, created_at) "
                "VALUES (?, ?, ?, ?)",
                (
                    username,
                    UserRole.MAINTAINER.value,
                    password_hash,
                    _current_timestamp(),
                ),
            )

    def create_user(
        self,
        username: str,
        role: UserRole,
        password_hash: str,
    ) -> None:
        with self._connection() as connection:
            connection.execute(
                "INSERT INTO users (username, role, password_hash, created_at) "
                "VALUES (?, ?, ?, ?)",
                (username, role.value, password_hash, _current_timestamp()),
            )

    def create_session(
        self,
        token_hash: str,
        username: str,
        lifetime_seconds: int = 3600,
    ) -> None:
        with self._connection() as connection:
            connection.execute(
                "DELETE FROM sessions WHERE expires_at <= ?",
                (time.time(),),
            )
            connection.execute(
                "INSERT INTO sessions (token_hash, username, expires_at) "
                "VALUES (?, ?, ?)",
                (token_hash, username, time.time() + lifetime_seconds),
            )

    def get_session_principal(self, token_hash: str) -> UserPrincipal | None:
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT users.username, users.role
                FROM sessions
                JOIN users ON users.username = sessions.username
                WHERE sessions.token_hash = ? AND sessions.expires_at > ?
                """,
                (token_hash, time.time()),
            ).fetchone()
        if row is None:
            return None
        return UserPrincipal(row["username"], UserRole(row["role"]))

    def end_session(self, token_hash: str) -> None:
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT users.username, users.role
                FROM sessions
                JOIN users ON users.username = sessions.username
                WHERE sessions.token_hash = ?
                """,
                (token_hash,),
            ).fetchone()
            if row is not None:
                self._insert_audit_event(
                    connection,
                    row["username"],
                    row["role"],
                    "session.logout",
                    "success",
                    {},
                )
                connection.execute(
                    "DELETE FROM sessions WHERE token_hash = ?",
                    (token_hash,),
                )

    def record_audit_event(
        self,
        username: str | None,
        role: UserRole | None,
        action: str,
        outcome: str,
        details: dict[str, object] | None = None,
    ) -> None:
        with self._connection() as connection:
            self._insert_audit_event(
                connection,
                username,
                role.value if role is not None else None,
                action,
                outcome,
                details or {},
            )

    def list_audit_events(
        self,
        username: str | None = None,
        limit: int = 100,
    ) -> tuple[AuditEvent, ...]:
        if not 1 <= limit <= 500:
            raise ValueError("Audit history limit must be between 1 and 500.")
        with self._connection() as connection:
            if username is None:
                rows = connection.execute(
                    "SELECT * FROM audit_events ORDER BY event_id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            else:
                rows = connection.execute(
                    "SELECT * FROM audit_events WHERE username = ? "
                    "ORDER BY event_id DESC LIMIT ?",
                    (username, limit),
                ).fetchall()
        events: list[AuditEvent] = []
        try:
            for row in rows:
                events.append(
                    AuditEvent(
                        event_id=row["event_id"],
                        occurred_at=row["occurred_at"],
                        username=row["username"],
                        role=row["role"],
                        action=row["action"],
                        outcome=row["outcome"],
                        details=json.loads(row["details_json"]),
                    )
                )
        except json.JSONDecodeError as error:
            raise SecurityStoreError(
                f"An audit event in '{self.database_path}' contains invalid JSON."
            ) from error
        return tuple(events)

    @staticmethod
    def _insert_audit_event(
        connection: sqlite3.Connection,
        username: str | None,
        role: str | None,
        action: str,
        outcome: str,
        details: dict[str, object],
    ) -> None:
        connection.execute(
            "INSERT INTO audit_events "
            "(occurred_at, username, role, action, outcome, details_json) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                _current_timestamp(),
                username,
                role,
                action,
                outcome,
                json.dumps(details, ensure_ascii=False, allow_nan=False),
            ),
        )


def database_path() -> Path:
    configured_path = os.environ.get("CSV_ANALYZER_DB")
    if configured_path:
        return Path(configured_path).expanduser()
    return Path.home() / ".csv-analyzer" / "platform.sqlite3"


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _current_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()
