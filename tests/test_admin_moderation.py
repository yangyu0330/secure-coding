from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

from flask import Flask
from flask.testing import FlaskClient
from marketplace.extensions import db
from marketplace.models import (
    AuditLog,
    Product,
    Report,
    ReportStatus,
    ReportTarget,
    User,
    UserStatus,
)
from marketplace.moderation.services import hide_product

from tests.test_moderation_support import (
    add_product,
    add_user,
    login,
    mark_reauthenticated,
)

pytest_plugins = ("tests.test_moderation_support",)

if TYPE_CHECKING:
    from uuid import UUID


def add_report(app: Flask, reporter_id: UUID, target_id: UUID) -> UUID:
    with app.app_context():
        report = Report()
        report.reporter_id = reporter_id
        report.target_type = ReportTarget.USER
        report.target_id = target_id
        report.reason = "관리자가 검토할 충분히 구체적인 신고 사유입니다."
        db.session.add(report)
        db.session.commit()
        return report.id


def authenticate_admin(app: Flask, client: FlaskClient, admin_id: UUID) -> None:
    mark_reauthenticated(app, admin_id)
    login(client, admin_id, recent=True)


def test_admin_list_when_user_is_not_admin_is_forbidden(
    moderation_app: Flask,
    moderation_client: FlaskClient,
) -> None:
    # Given
    user_id = add_user(moderation_app, "ordinary")
    login(moderation_client, user_id)

    # When
    response = moderation_client.get("/admin/reports")

    # Then
    assert response.status_code == 403


def test_admin_list_when_reauthentication_expired_redirects(
    moderation_app: Flask,
    moderation_client: FlaskClient,
) -> None:
    # Given
    admin_id = add_user(moderation_app, "admin", admin=True)
    authenticate_admin(moderation_app, moderation_client, admin_id)
    clock = moderation_app.extensions["auth_clock"]
    clock.instant += timedelta(minutes=10, microseconds=1)

    # When
    response = moderation_client.get("/admin/reports")

    # Then
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/auth/reauth")


def test_admin_lists_use_bounded_pagination(
    moderation_app: Flask,
    moderation_client: FlaskClient,
) -> None:
    # Given
    admin_id = add_user(moderation_app, "admin", admin=True)
    authenticate_admin(moderation_app, moderation_client, admin_id)

    # When
    reports = moderation_client.get("/admin/reports?page=1")
    users = moderation_client.get("/admin/users?page=1")
    products = moderation_client.get("/admin/products?page=1")
    invalid = moderation_client.get("/admin/reports?page=0")

    # Then
    assert (reports.status_code, users.status_code, products.status_code) == (200, 200, 200)
    assert invalid.status_code == 400


def test_admin_resolve_when_report_is_open_updates_and_audits(
    moderation_app: Flask,
    moderation_client: FlaskClient,
) -> None:
    # Given
    admin_id = add_user(moderation_app, "admin", admin=True)
    reporter_id = add_user(moderation_app, "reporter")
    target_id = add_user(moderation_app, "target")
    report_id = add_report(moderation_app, reporter_id, target_id)
    authenticate_admin(moderation_app, moderation_client, admin_id)

    # When
    response = moderation_client.post(
        f"/admin/reports/{report_id}/review",
        data={"status": "RESOLVED"},
    )

    # Then
    assert response.status_code == 302
    with moderation_app.app_context():
        report = db.session.get(Report, report_id)
        audit = db.session.execute(db.select(AuditLog)).scalar_one()
        assert report is not None
        assert (report.status, report.resolved_by_id) == (ReportStatus.RESOLVED, admin_id)
        assert (audit.action, audit.actor_id, audit.entity_id) == (
            "report.resolve",
            admin_id,
            report_id,
        )


def test_admin_review_when_report_is_final_rejects_illegal_transition(
    moderation_app: Flask,
    moderation_client: FlaskClient,
) -> None:
    # Given
    admin_id = add_user(moderation_app, "admin", admin=True)
    reporter_id = add_user(moderation_app, "reporter")
    target_id = add_user(moderation_app, "target")
    report_id = add_report(moderation_app, reporter_id, target_id)
    with moderation_app.app_context():
        report = db.session.get(Report, report_id)
        assert report is not None
        report.status = ReportStatus.DISMISSED
        db.session.commit()
    authenticate_admin(moderation_app, moderation_client, admin_id)

    # When
    response = moderation_client.post(
        f"/admin/reports/{report_id}/review",
        data={"status": "RESOLVED"},
    )

    # Then
    assert response.status_code == 409


def test_admin_hide_product_updates_product_and_safe_audit(
    moderation_app: Flask,
    moderation_client: FlaskClient,
) -> None:
    # Given
    admin_id = add_user(moderation_app, "admin", admin=True)
    seller_id = add_user(moderation_app, "seller")
    product_id = add_product(moderation_app, seller_id)
    authenticate_admin(moderation_app, moderation_client, admin_id)

    # When
    response = moderation_client.post(f"/admin/products/{product_id}/hide")

    # Then
    assert response.status_code == 302
    with moderation_app.app_context():
        product = db.session.get(Product, product_id)
        audit = db.session.execute(db.select(AuditLog)).scalar_one()
        assert product is not None
        assert not product.is_active
        assert (audit.action, audit.entity_type, audit.entity_id) == (
            "product.hide",
            "PRODUCT",
            product_id,
        )
        assert "password" not in audit.action.casefold()
        assert "token" not in audit.action.casefold()


def test_admin_suspend_user_revokes_existing_session_version_and_audits(
    moderation_app: Flask,
    moderation_client: FlaskClient,
) -> None:
    # Given
    admin_id = add_user(moderation_app, "admin", admin=True)
    target_id = add_user(moderation_app, "target")
    authenticate_admin(moderation_app, moderation_client, admin_id)

    # When
    response = moderation_client.post(f"/admin/users/{target_id}/suspend")

    # Then
    assert response.status_code == 302
    with moderation_app.app_context():
        target = db.session.get(User, target_id)
        audit = db.session.execute(db.select(AuditLog)).scalar_one()
        assert target is not None
        assert (target.status, target.session_version) == (UserStatus.SUSPENDED, 2)
        assert (audit.action, audit.entity_type, audit.entity_id) == (
            "user.suspend",
            "USER",
            target_id,
        )


def test_admin_suspend_when_target_is_self_is_rejected(
    moderation_app: Flask,
    moderation_client: FlaskClient,
) -> None:
    # Given
    admin_id = add_user(moderation_app, "admin", admin=True)
    authenticate_admin(moderation_app, moderation_client, admin_id)

    # When
    response = moderation_client.post(f"/admin/users/{admin_id}/suspend")

    # Then
    assert response.status_code == 409


def test_admin_mutation_when_commit_fails_rolls_back_entity_and_audit(
    moderation_app: Flask,
) -> None:
    # Given
    admin_id = add_user(moderation_app, "admin", admin=True)
    seller_id = add_user(moderation_app, "seller")
    product_id = add_product(moderation_app, seller_id)

    # When
    with moderation_app.app_context():
        admin = db.session.get(User, admin_id)
        assert admin is not None
        hide_product(admin, product_id)
        db.session.rollback()

    # Then
    with moderation_app.app_context():
        product = db.session.get(Product, product_id)
        assert product is not None
        assert product.is_active
        assert db.session.scalar(db.select(AuditLog)) is None


def test_admin_mutation_requires_csrf_when_enabled(
    moderation_app: Flask,
    moderation_client: FlaskClient,
) -> None:
    # Given
    admin_id = add_user(moderation_app, "admin", admin=True)
    seller_id = add_user(moderation_app, "seller")
    product_id = add_product(moderation_app, seller_id)
    authenticate_admin(moderation_app, moderation_client, admin_id)
    moderation_app.config["WTF_CSRF_ENABLED"] = True

    # When
    response = moderation_client.post(f"/admin/products/{product_id}/hide")

    # Then
    assert response.status_code == 400


def test_admin_review_rejects_unknown_status_without_mass_assignment(
    moderation_app: Flask,
    moderation_client: FlaskClient,
) -> None:
    # Given
    admin_id = add_user(moderation_app, "admin", admin=True)
    reporter_id = add_user(moderation_app, "reporter")
    target_id = add_user(moderation_app, "target")
    report_id = add_report(moderation_app, reporter_id, target_id)
    authenticate_admin(moderation_app, moderation_client, admin_id)

    # When
    response = moderation_client.post(
        f"/admin/reports/{report_id}/review",
        data={"status": "OPEN", "resolved_by_id": str(reporter_id)},
    )

    # Then
    assert response.status_code == 400
