"""Typed request-boundary parsers for reporting and moderation."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Final, Self

from marketplace.models import ReportStatus, ReportTarget

MIN_REASON_LENGTH: Final = 20
MAX_REASON_LENGTH: Final = 1_000
MAX_PAGE: Final = 100_000


@dataclass(frozen=True, slots=True)
class ReportSubmission:
    """Validated report target and bounded reason."""

    target_type: ReportTarget
    target_id: uuid.UUID
    reason: str

    @classmethod
    def parse(cls, raw_type: str, raw_id: str, raw_reason: str) -> Self | None:
        """Parse an untrusted report form without exposing target existence."""
        match raw_type:
            case "USER":
                target_type = ReportTarget.USER
            case "PRODUCT":
                target_type = ReportTarget.PRODUCT
            case _:
                return None
        try:
            target_id = uuid.UUID(raw_id)
        except ValueError:
            return None
        reason = raw_reason.strip()
        if not MIN_REASON_LENGTH <= len(reason) <= MAX_REASON_LENGTH:
            return None
        return cls(target_type=target_type, target_id=target_id, reason=reason)


def parse_page(raw_page: str) -> int | None:
    """Parse a positive bounded list page."""
    try:
        page = int(raw_page)
    except ValueError:
        return None
    return page if 1 <= page <= MAX_PAGE else None


def parse_review_status(raw_status: str) -> ReportStatus | None:
    """Accept only final moderation states."""
    match raw_status:
        case "RESOLVED":
            return ReportStatus.RESOLVED
        case "DISMISSED":
            return ReportStatus.DISMISSED
        case _:
            return None
