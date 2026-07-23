"""Closed domain variants persisted by the marketplace."""

from enum import StrEnum, unique


@unique
class UserRole(StrEnum):
    USER = "USER"
    ADMIN = "ADMIN"


@unique
class UserStatus(StrEnum):
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"


@unique
class ChatKind(StrEnum):
    GLOBAL = "GLOBAL"
    DIRECT = "DIRECT"


@unique
class ReportTarget(StrEnum):
    USER = "USER"
    PRODUCT = "PRODUCT"


@unique
class ReportStatus(StrEnum):
    OPEN = "OPEN"
    RESOLVED = "RESOLVED"
    DISMISSED = "DISMISSED"
