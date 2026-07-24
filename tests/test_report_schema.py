from __future__ import annotations

from pathlib import Path

import pytest
from flask import Flask
from marketplace import create_app
from marketplace.config import RuntimeOverrides
from marketplace.extensions import db
from marketplace.models import Report, ReportStatus, ReportTarget, User
from sqlalchemy.exc import IntegrityError


@pytest.fixture
def schema_app(tmp_path: Path) -> Flask:
    database_path = tmp_path / "report-schema.sqlite"
    overrides: RuntimeOverrides = {
        "SECRET_KEY": "test-report-schema-secret",
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database_path.as_posix()}",
        "TESTING": True,
    }
    app = create_app("testing", overrides)
    with app.app_context():
        db.create_all()
    return app


def test_report_when_open_duplicate_bypasses_service_database_rejects_it(
    schema_app: Flask,
) -> None:
    # Given
    with schema_app.app_context():
        reporter = User.with_password("Reporter", "Long-password-123")
        target = User.with_password("Target", "Long-password-456")
        db.session.add_all([reporter, target])
        db.session.commit()
        first = Report()
        first.reporter_id = reporter.id
        first.target_type = ReportTarget.USER
        first.target_id = target.id
        first.reason = "직접 삽입에서도 중복을 거부해야 하는 충분한 신고 사유입니다."
        first.status = ReportStatus.OPEN
        db.session.add(first)
        db.session.commit()

        duplicate = Report()
        duplicate.reporter_id = reporter.id
        duplicate.target_type = ReportTarget.USER
        duplicate.target_id = target.id
        duplicate.reason = "서비스를 우회한 두 번째 열린 신고도 거부되어야 합니다."
        duplicate.status = ReportStatus.OPEN
        db.session.add(duplicate)

        # When / Then
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()


def test_report_when_previous_report_is_final_database_allows_new_open_report(
    schema_app: Flask,
) -> None:
    # Given
    with schema_app.app_context():
        reporter = User.with_password("Reporter", "Long-password-123")
        target = User.with_password("Target", "Long-password-456")
        db.session.add_all([reporter, target])
        db.session.commit()
        first = Report()
        first.reporter_id = reporter.id
        first.target_type = ReportTarget.USER
        first.target_id = target.id
        first.reason = "처리가 끝난 첫 번째 신고에 대한 충분한 신고 사유입니다."
        first.status = ReportStatus.RESOLVED
        db.session.add(first)
        db.session.commit()

        # When
        second = Report()
        second.reporter_id = reporter.id
        second.target_type = ReportTarget.USER
        second.target_id = target.id
        second.reason = "새로 발생한 문제에 대한 두 번째 충분한 신고 사유입니다."
        second.status = ReportStatus.OPEN
        db.session.add(second)
        db.session.commit()

        # Then
        assert db.session.scalar(db.select(db.func.count()).select_from(Report)) == 2
