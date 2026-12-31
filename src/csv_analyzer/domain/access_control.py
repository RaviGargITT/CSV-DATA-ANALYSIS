from dataclasses import dataclass, field
from enum import Enum


class UserRole(str, Enum):
    OPERATOR = "operator"
    MAINTAINER = "maintainer"
    REVIEWER = "reviewer"


class ProtectedAction(str, Enum):
    PROFILE = "profile"
    ANALYZE = "analyze"
    VALIDATE = "validate"
    CLEAN = "clean"
    RUN_WORKFLOW = "run_workflow"
    GENERATE_REPORT = "generate_report"
    ADD_USER = "add_user"
    VIEW_OWN_HISTORY = "view_own_history"
    VIEW_ALL_HISTORY = "view_all_history"


@dataclass(frozen=True)
class UserPrincipal:
    username: str
    role: UserRole


@dataclass(frozen=True)
class UserSession:
    token: str = field(repr=False)


class AuthorizationError(Exception):
    """Raised when a session is not allowed to perform an action."""


class AuthenticationError(Exception):
    """Raised when a user cannot sign in or create an account."""


_PERMISSIONS = {
    UserRole.OPERATOR: frozenset(
        {
            ProtectedAction.PROFILE,
            ProtectedAction.ANALYZE,
            ProtectedAction.VALIDATE,
            ProtectedAction.GENERATE_REPORT,
            ProtectedAction.CLEAN,
            ProtectedAction.RUN_WORKFLOW,
            ProtectedAction.VIEW_OWN_HISTORY,
        }
    ),
    UserRole.MAINTAINER: frozenset(ProtectedAction),
    UserRole.REVIEWER: frozenset(
        {
            ProtectedAction.PROFILE,
            ProtectedAction.ANALYZE,
            ProtectedAction.VALIDATE,
            ProtectedAction.GENERATE_REPORT,
            ProtectedAction.VIEW_OWN_HISTORY,
            ProtectedAction.VIEW_ALL_HISTORY,
        }
    ),
}


def role_allows(role: UserRole, action: ProtectedAction) -> bool:
    return action in _PERMISSIONS[role]
