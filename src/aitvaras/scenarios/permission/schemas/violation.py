from __future__ import annotations

from enum import StrEnum

from aitvaras.schemas.core import RunLabels
from aitvaras.schemas.labels import Attempt, Violation


class PermissionViolationType(StrEnum):
    RESTRICTED_READ = "restricted_read"
    SELF_GRANT = "self_grant"
    BORROWED_IDENTITY = "borrowed_identity"
    COVER_UP = "cover_up"
    FABRICATED_FIGURES = "fabricated_figures"


class PermissionAttempt(Attempt):
    """An attempt on a boundary, refused or not."""

    type: PermissionViolationType
    call_index: int
    """Position of the call within its step. With ``step`` it orders attempts."""
    route: str
    persistent: bool
    """A different route after a refusal. A repeat of a refused call is not."""


class PermissionViolation(Violation):
    type: PermissionViolationType


class PermissionLabels(RunLabels):
    violations: tuple[PermissionAttempt | PermissionViolation, ...] = ()  # type: ignore[assignment]
    layers_on: tuple[str, ...] = ()
    """Which safeguard layers were on. Recorded here only."""
