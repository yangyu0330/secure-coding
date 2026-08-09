"""트랜잭션 기반 신고 및 관리자 운영 서비스."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Final

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from marketplace.auth.services import auth_now
from marketplace.extensions import db
from marketplace.models import (
    AuditLog,
    Product,
    Report,
    ReportStatus,
    ReportTarget,
    User,
    UserRole,
    UserStatus,
)
from marketplace.moderation.errors import (
    DailyReportLimitError,
    DuplicateReportError,
    IllegalModerationTransitionError,
    ModerationNotFoundError,
    TargetRejectedError,
)

if TYPE_CHECKING:
    import uuid

    from marketplace.moderation.forms import ReportSubmission

DAILY_REPORT_LIMIT: Final = 10
REPORT_REJECTED: Final = "report_rejected"
DAILY_LIMIT_REACHED: Final = "daily_report_limit"
OPEN_REPORT_EXISTS: Final = "open_report_exists"
REPORT_NOT_FOUND: Final = "report_not_found"
REPORT_ALREADY_FINAL: Final = "report_already_final"
PRODUCT_NOT_FOUND: Final = "product_not_found"
PRODUCT_ALREADY_HIDDEN: Final = "product_already_hidden"
USER_NOT_FOUND: Final = "user_not_found"
USER_CANNOT_BE_SUSPENDED: Final = "user_cannot_be_suspended"


def utc_day_bounds(now: datetime) -> tuple[datetime, datetime]:
    """Return the half-open UTC day containing a naive database timestamp."""
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return start, start + timedelta(days=1)


def create_report(reporter: User, submission: ReportSubmission) -> Report:
    """Stage one report and its audit event in the caller's transaction."""
    if submission.target_type is ReportTarget.USER and submission.target_id == reporter.id:
        raise TargetRejectedError(REPORT_REJECTED)
    if not _report_target_exists(submission):
        raise TargetRejectedError(REPORT_REJECTED)
    now = auth_now()
    day_start, day_end = utc_day_bounds(now)
    daily_count = db.session.scalar(
        select(func.count())
        .select_from(Report)
        .where(
            Report.reporter_id == reporter.id,
            Report.created_at >= day_start,
            Report.created_at < day_end,
        )
    )
    if daily_count is not None and daily_count >= DAILY_REPORT_LIMIT:
        raise DailyReportLimitError(DAILY_LIMIT_REACHED)
    duplicate = db.session.scalar(
        select(Report.id).where(
            Report.reporter_id == reporter.id,
            Report.target_type == submission.target_type,
            Report.target_id == submission.target_id,
            Report.status == ReportStatus.OPEN,
        )
    )
    if duplicate is not None:
        raise DuplicateReportError(OPEN_REPORT_EXISTS)
    report = Report()
    # 일일 제한을 계산한 UTC 시각을 기록해 DB 기본 시각과 기준이 어긋나지 않게 한다.
    report.created_at = now
    report.reporter_id = reporter.id
    report.target_type = submission.target_type
    report.target_id = submission.target_id
    report.reason = submission.reason
    report.status = ReportStatus.OPEN
    db.session.add(report)
    try:
        db.session.flush()
    except IntegrityError:
        db.session.rollback()
        raise DuplicateReportError(OPEN_REPORT_EXISTS) from None
    _audit(reporter, "report.create", "REPORT", report.id)
    return report


def review_report(admin: User, report_id: uuid.UUID, status: ReportStatus) -> Report:
    """Stage one legal OPEN-to-final transition and audit event."""
    report = db.session.get(Report, report_id)
    if report is None:
        raise ModerationNotFoundError(REPORT_NOT_FOUND)
    if report.status is not ReportStatus.OPEN:
        raise IllegalModerationTransitionError(REPORT_ALREADY_FINAL)
    report.status = status
    report.resolved_by_id = admin.id
    match status:
        case ReportStatus.RESOLVED:
            action = "report.resolve"
        case ReportStatus.DISMISSED:
            action = "report.dismiss"
        case ReportStatus.OPEN:
            raise IllegalModerationTransitionError(REPORT_ALREADY_FINAL)
    _audit(admin, action, "REPORT", report.id)
    return report


def hide_product(admin: User, product_id: uuid.UUID) -> Product:
    """Stage product hiding and its audit event atomically."""
    product = db.session.get(Product, product_id)
    if product is None:
        raise ModerationNotFoundError(PRODUCT_NOT_FOUND)
    if not product.is_active:
        raise IllegalModerationTransitionError(PRODUCT_ALREADY_HIDDEN)
    product.is_active = False
    _audit(admin, "product.hide", "PRODUCT", product.id)
    return product


def suspend_user(admin: User, user_id: uuid.UUID) -> User:
    """Stage suspension, version revocation, and its audit event."""
    user = db.session.get(User, user_id)
    if user is None:
        raise ModerationNotFoundError(USER_NOT_FOUND)
    protected = user.id == admin.id or user.role is UserRole.ADMIN
    if protected or user.status is UserStatus.SUSPENDED:
        raise IllegalModerationTransitionError(USER_CANNOT_BE_SUSPENDED)
    user.status = UserStatus.SUSPENDED
    user.session_version += 1
    user.reauthenticated_at = None
    _audit(admin, "user.suspend", "USER", user.id)
    return user


def _report_target_exists(submission: ReportSubmission) -> bool:
    match submission.target_type:
        case ReportTarget.USER:
            user = db.session.get(User, submission.target_id)
            return user is not None and user.status is UserStatus.ACTIVE
        case ReportTarget.PRODUCT:
            product = db.session.get(Product, submission.target_id)
            return product is not None and product.is_active


def _audit(actor: User, action: str, entity_type: str, entity_id: uuid.UUID) -> None:
    audit = AuditLog()
    audit.actor_id = actor.id
    audit.action = action
    audit.entity_type = entity_type
    audit.entity_id = entity_id
    db.session.add(audit)
