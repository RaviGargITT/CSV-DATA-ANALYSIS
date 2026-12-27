from dataclasses import dataclass

from csv_analyzer.domain.access_control import UserRole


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
