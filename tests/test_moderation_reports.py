from __future__ import annotations

from datetime import UTC, datetime, timedelta

from flask import Flask
from flask.testing import FlaskClient
from marketplace.extensions import db
from marketplace.models import AuditLog, Report, ReportStatus, ReportTarget
from marketplace.moderation.services import utc_day_bounds

from tests.test_moderation_support import (
    add_product,
    add_user,
    login,
)

pytest_plugins = ("tests.test_moderation_support",)


def _report_data(target_type: str, target_id: object, reason: str | None = None) -> dict[str, str]:
    return {
        "target_type": target_type,
        "target_id": str(target_id),
        "reason": reason or "거래 안전을 위해 확인이 필요한 신고 사유입니다.",
    }


def test_report_when_product_exists_persists_open_report_and_audit(
    moderation_app: Flask,
    moderation_client: FlaskClient,
) -> None:
    # Given
    reporter_id = add_user(moderation_app, "reporter")
    seller_id = add_user(moderation_app, "seller")
    product_id = add_product(moderation_app, seller_id)
    login(moderation_client, reporter_id)

    # When
    response = moderation_client.post(
        "/reports",
        data=_report_data("PRODUCT", product_id),
    )

    # Then
    assert response.status_code == 302
    with moderation_app.app_context():
        report = db.session.execute(db.select(Report)).scalar_one()
        audit = db.session.execute(db.select(AuditLog)).scalar_one()
        assert (report.reporter_id, report.target_type, report.target_id, report.status) == (
            reporter_id,
            ReportTarget.PRODUCT,
            product_id,
            ReportStatus.OPEN,
        )
        assert (audit.actor_id, audit.action, audit.entity_type, audit.entity_id) == (
            reporter_id,
            "report.create",
            "REPORT",
            report.id,
        )


def test_report_when_target_does_not_exist_returns_generic_rejection(
    moderation_app: Flask,
    moderation_client: FlaskClient,
) -> None:
    # Given
    reporter_id = add_user(moderation_app, "reporter")
    login(moderation_client, reporter_id)

    # When
    response = moderation_client.post(
        "/reports",
        data=_report_data("USER", "00000000-0000-0000-0000-000000000001"),
    )

    # Then
    assert response.status_code == 400
    assert b"report_rejected" in response.data
    with moderation_app.app_context():
        assert db.session.scalar(db.select(Report)) is None


def test_report_when_target_shape_is_invalid_returns_same_generic_rejection(
    moderation_app: Flask,
    moderation_client: FlaskClient,
) -> None:
    # Given
    reporter_id = add_user(moderation_app, "reporter")
    login(moderation_client, reporter_id)

    # When
    response = moderation_client.post(
        "/reports",
        data=_report_data("USER", "not-a-uuid"),
    )

    # Then
    assert response.status_code == 400
    assert b"report_rejected" in response.data


def test_report_when_user_reports_self_is_rejected(
    moderation_app: Flask,
    moderation_client: FlaskClient,
) -> None:
    # Given
    reporter_id = add_user(moderation_app, "reporter")
    login(moderation_client, reporter_id)

    # When
    response = moderation_client.post(
        "/reports",
        data=_report_data("USER", reporter_id),
    )

    # Then
    assert response.status_code == 400


def test_report_when_open_duplicate_exists_is_rejected(
    moderation_app: Flask,
    moderation_client: FlaskClient,
) -> None:
    # Given
    reporter_id = add_user(moderation_app, "reporter")
    target_id = add_user(moderation_app, "target")
    login(moderation_client, reporter_id)
    first = moderation_client.post("/reports", data=_report_data("USER", target_id))
    assert first.status_code == 302

    # When
    response = moderation_client.post("/reports", data=_report_data("USER", target_id))

    # Then
    assert response.status_code == 409
    with moderation_app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(Report)) == 1


def test_report_when_tenth_of_day_is_created_and_eleventh_is_rejected(
    moderation_app: Flask,
    moderation_client: FlaskClient,
) -> None:
    # Given
    reporter_id = add_user(moderation_app, "reporter")
    target_ids = [add_user(moderation_app, f"target_{index}") for index in range(11)]
    login(moderation_client, reporter_id)

    # When
    responses = [
        moderation_client.post("/reports", data=_report_data("USER", target_id))
        for target_id in target_ids
    ]

    # Then
    assert [response.status_code for response in responses[:10]] == [302] * 10
    assert responses[10].status_code == 429
    with moderation_app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(Report)) == 10


def test_report_when_old_reports_exist_does_not_consume_today_limit(
    moderation_app: Flask,
    moderation_client: FlaskClient,
) -> None:
    # Given
    reporter_id = add_user(moderation_app, "reporter")
    target_ids = [add_user(moderation_app, f"old_target_{index}") for index in range(11)]
    with moderation_app.app_context():
        yesterday = datetime(2026, 7, 23, 3, 0, tzinfo=UTC).replace(tzinfo=None)
        for target_id in target_ids[:10]:
            report = Report()
            report.reporter_id = reporter_id
            report.target_type = ReportTarget.USER
            report.target_id = target_id
            report.reason = "어제 작성된 유효한 신고 사유입니다."
            report.created_at = yesterday
            report.updated_at = yesterday
            db.session.add(report)
        db.session.commit()
    login(moderation_client, reporter_id)

    # When
    response = moderation_client.post(
        "/reports",
        data=_report_data("USER", target_ids[10]),
    )

    # Then
    assert response.status_code == 302


def test_report_reason_accepts_approved_1000_character_boundary(
    moderation_app: Flask,
    moderation_client: FlaskClient,
) -> None:
    # Given
    reporter_id = add_user(moderation_app, "reporter")
    target_id = add_user(moderation_app, "target")
    login(moderation_client, reporter_id)

    # When
    response = moderation_client.post(
        "/reports",
        data=_report_data("USER", target_id, reason="가" * 1000),
    )

    # Then
    assert response.status_code == 302


def test_report_reason_outside_bounds_is_rejected(
    moderation_app: Flask,
    moderation_client: FlaskClient,
) -> None:
    # Given
    reporter_id = add_user(moderation_app, "reporter")
    target_id = add_user(moderation_app, "target")
    login(moderation_client, reporter_id)

    # When
    short = moderation_client.post(
        "/reports",
        data=_report_data("USER", target_id, reason="짧은 사유"),
    )
    long = moderation_client.post(
        "/reports",
        data=_report_data("USER", target_id, reason="가" * 1001),
    )

    # Then
    assert short.status_code == 400
    assert long.status_code == 400


def test_report_daily_window_uses_bounded_utc_day() -> None:
    # Given / When
    instant = datetime(2026, 7, 24, 23, 59, 59, tzinfo=UTC).replace(tzinfo=None)
    start, end = utc_day_bounds(instant)

    # Then
    assert end - start == timedelta(days=1)
    assert start == datetime(2026, 7, 24, tzinfo=UTC).replace(tzinfo=None)
