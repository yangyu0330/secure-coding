"""CSRF-protected reporting and administrative moderation routes."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from flask import Blueprint, abort, redirect, render_template, request, url_for

from marketplace.auth.policies import (
    active_login_required,
    admin_required,
    recent_reauth_required,
    session_user,
)
from marketplace.extensions import db
from marketplace.models import Product, Report, User
from marketplace.moderation.errors import (
    DailyReportLimitError,
    DuplicateReportError,
    IllegalModerationTransitionError,
    ModerationNotFoundError,
    TargetRejectedError,
)
from marketplace.moderation.forms import ReportSubmission, parse_page, parse_review_status
from marketplace.moderation.services import (
    create_report,
    hide_product,
    review_report,
    suspend_user,
)

if TYPE_CHECKING:
    import uuid

    from flask.typing import ResponseReturnValue

PAGE_SIZE: Final = 20
moderation_blueprint = Blueprint("moderation", __name__, url_prefix="/reports")
admin_blueprint = Blueprint("admin", __name__, url_prefix="/admin")


@moderation_blueprint.get("/new")
@active_login_required
def new_report() -> ResponseReturnValue:
    """Render one generic user or product report form."""
    return render_template("moderation/report_form.html")


@moderation_blueprint.post("")
@active_login_required
def submit_report() -> ResponseReturnValue:
    """Create one bounded report without revealing invalid target details."""
    reporter = session_user()
    if reporter is None:
        abort(401)
    submission = ReportSubmission.parse(
        request.form.get("target_type", ""),
        request.form.get("target_id", ""),
        request.form.get("reason", ""),
    )
    if submission is None:
        return render_template("moderation/report_form.html", error="report_rejected"), 400
    try:
        _ = create_report(reporter, submission)
        db.session.commit()
    except TargetRejectedError:
        db.session.rollback()
        return render_template("moderation/report_form.html", error="report_rejected"), 400
    except DuplicateReportError:
        db.session.rollback()
        return render_template("moderation/report_form.html", error="report_rejected"), 409
    except DailyReportLimitError:
        db.session.rollback()
        return render_template("moderation/report_form.html", error="report_rejected"), 429
    return redirect(url_for("moderation.new_report", submitted="1"))


@admin_blueprint.get("/reports")
@admin_required
@recent_reauth_required
def report_list() -> ResponseReturnValue:
    """List reports with bounded deterministic pagination."""
    page = parse_page(request.args.get("page", "1"))
    if page is None:
        return render_template("admin/reports.html", pagination=None), 400
    pagination = db.paginate(
        db.select(Report).order_by(Report.created_at.desc()),
        page=page,
        per_page=PAGE_SIZE,
        max_per_page=PAGE_SIZE,
        error_out=False,
    )
    return render_template("admin/reports.html", pagination=pagination)


@admin_blueprint.get("/users")
@admin_required
@recent_reauth_required
def user_list() -> ResponseReturnValue:
    """List users with bounded deterministic pagination."""
    page = parse_page(request.args.get("page", "1"))
    if page is None:
        return render_template("admin/users.html", pagination=None), 400
    pagination = db.paginate(
        db.select(User).order_by(User.created_at.desc()),
        page=page,
        per_page=PAGE_SIZE,
        max_per_page=PAGE_SIZE,
        error_out=False,
    )
    return render_template("admin/users.html", pagination=pagination)


@admin_blueprint.get("/products")
@admin_required
@recent_reauth_required
def product_list() -> ResponseReturnValue:
    """List products with bounded deterministic pagination."""
    page = parse_page(request.args.get("page", "1"))
    if page is None:
        return render_template("admin/products.html", pagination=None), 400
    pagination = db.paginate(
        db.select(Product).order_by(Product.created_at.desc()),
        page=page,
        per_page=PAGE_SIZE,
        max_per_page=PAGE_SIZE,
        error_out=False,
    )
    return render_template("admin/products.html", pagination=pagination)


@admin_blueprint.post("/reports/<uuid:report_id>/review")
@admin_required
@recent_reauth_required
def review(report_id: uuid.UUID) -> ResponseReturnValue:
    """Resolve or dismiss an OPEN report through an explicit allowlist."""
    status = parse_review_status(request.form.get("status", ""))
    if status is None:
        return render_template("admin/action_error.html", error="invalid_action"), 400
    admin = session_user()
    if admin is None:
        abort(403)
    try:
        _ = review_report(admin, report_id, status)
        db.session.commit()
    except ModerationNotFoundError:
        db.session.rollback()
        abort(404)
    except IllegalModerationTransitionError:
        db.session.rollback()
        return render_template("admin/action_error.html", error="stale_action"), 409
    return redirect(url_for("admin.report_list"))


@admin_blueprint.post("/products/<uuid:product_id>/hide")
@admin_required
@recent_reauth_required
def hide(product_id: uuid.UUID) -> ResponseReturnValue:
    """Hide one active listing and persist a matching audit event."""
    admin = session_user()
    if admin is None:
        abort(403)
    try:
        _ = hide_product(admin, product_id)
        db.session.commit()
    except ModerationNotFoundError:
        db.session.rollback()
        abort(404)
    except IllegalModerationTransitionError:
        db.session.rollback()
        return render_template("admin/action_error.html", error="stale_action"), 409
    return redirect(url_for("admin.product_list"))


@admin_blueprint.post("/users/<uuid:user_id>/suspend")
@admin_required
@recent_reauth_required
def suspend(user_id: uuid.UUID) -> ResponseReturnValue:
    """Suspend one ordinary active user and revoke existing sessions."""
    admin = session_user()
    if admin is None:
        abort(403)
    try:
        _ = suspend_user(admin, user_id)
        db.session.commit()
    except ModerationNotFoundError:
        db.session.rollback()
        abort(404)
    except IllegalModerationTransitionError:
        db.session.rollback()
        return render_template("admin/action_error.html", error="stale_action"), 409
    return redirect(url_for("admin.user_list"))
