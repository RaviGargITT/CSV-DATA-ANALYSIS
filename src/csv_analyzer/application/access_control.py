import re
from collections.abc import Callable
from typing import TypeVar

from csv_analyzer.domain.access_control import (
    AuthorizationError,
    ProtectedAction,
    UserPrincipal,
    UserRole,
    UserSession,
    role_allows,
)
from csv_analyzer.infrastructure.security_repository import (
    SecurityRepository,
    hash_session_token,
)


Result = TypeVar("Result")
_USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{3,64}$")


def require_permission(
    repository: SecurityRepository,
    session: UserSession,
    action: ProtectedAction,
) -> UserPrincipal:
    principal = repository.get_session_principal(hash_session_token(session.token))
    if principal is None:
        repository.record_audit_event(
            None,
            None,
            action.value,
            "denied",
            {"reason": "invalid or expired session"},
        )
        raise AuthorizationError("Your session is invalid or has expired.")
    if not role_allows(principal.role, action):
        repository.record_audit_event(
            principal.username,
            principal.role,
            action.value,
            "denied",
            {"reason": "role does not permit this action"},
        )
        raise AuthorizationError(
            f"Role '{principal.role.value}' is not allowed to perform "
            f"'{action.value}'."
        )
    return principal


def record_action(
    repository: SecurityRepository,
    principal: UserPrincipal,
    action: ProtectedAction,
    outcome: str,
    details: dict[str, object] | None = None,
) -> None:
    repository.record_audit_event(
        principal.username,
        principal.role,
        action.value,
        outcome,
        details,
    )


def validate_username(username: str) -> str:
    normalized = username.strip()
    if not _USERNAME_PATTERN.fullmatch(normalized):
        raise ValueError(
            "Username must be 3-64 characters using letters, digits, '.', '_' or '-'."
        )
    return normalized


def run_authorized(
    repository: SecurityRepository,
    session: UserSession,
    action: ProtectedAction,
    operation: Callable[[], Result],
    expected_errors: tuple[type[Exception], ...],
) -> Result:
    principal = require_permission(repository, session, action)
    try:
        result = operation()
    except expected_errors as error:
        record_action(
            repository,
            principal,
            action,
            "failed",
            {"error": str(error)},
        )
        raise
    record_action(repository, principal, action, "success")
    return result
