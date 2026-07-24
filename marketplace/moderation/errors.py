"""Typed moderation failures handled at the HTTP boundary."""

from dataclasses import dataclass
from typing import override


@dataclass(frozen=True, slots=True)
class ModerationError(Exception):
    """Base typed moderation failure."""

    code: str

    @override
    def __str__(self) -> str:
        """Return the stable boundary-safe error code."""
        return self.code


class TargetRejectedError(ModerationError):
    """Hide whether an invalid report target exists."""


class DuplicateReportError(ModerationError):
    """Reject a second open report for the same target."""


class DailyReportLimitError(ModerationError):
    """Reject an eleventh report during one UTC day."""


class ModerationNotFoundError(ModerationError):
    """Signal a missing administrative target."""


class IllegalModerationTransitionError(ModerationError):
    """Reject stale or prohibited moderation actions."""
