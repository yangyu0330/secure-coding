from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import pytest
from flask import Flask
from marketplace import create_app
from marketplace.config import RuntimeOverrides
from marketplace.extensions import db


@pytest.fixture
def app(tmp_path: Path) -> Generator[Flask]:
    # Given
    database_path = tmp_path / "foundation.sqlite"
    overrides: RuntimeOverrides = {
        "SECRET_KEY": "test-only-secret-value",
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database_path.as_posix()}",
        "TESTING": True,
    }
    flask_app = create_app("testing", overrides)

    with flask_app.app_context():
        db.create_all()
        yield flask_app
        db.session.remove()
        db.drop_all()
