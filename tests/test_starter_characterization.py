from __future__ import annotations

import ast
import subprocess
from pathlib import Path

import pytest
from marketplace import create_app
from marketplace.config import RuntimeOverrides


def test_root_when_anonymous_returns_success() -> None:
    # Given
    overrides: RuntimeOverrides = {
        "SECRET_KEY": "test-only-characterization-secret",
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "TESTING": True,
    }
    app = create_app("testing", overrides)
    client = app.test_client()

    # When
    response = client.get("/")

    # Then
    assert response.status_code == 200


def test_starter_source_when_read_from_history_contains_literal_secret() -> None:
    # Given
    repository = Path.cwd()
    if not (repository / ".git").is_dir():
        pytest.skip("starter provenance is verified only in a Git checkout")
    completed = subprocess.run(
        [
            "git",
            "-c",
            f"safe.directory={repository}",
            "show",
            "47ae2f2:app.py",
        ],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )

    # When
    tree = ast.parse(completed.stdout)
    literal_secret_assignments = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Assign)
        and isinstance(node.value, ast.Constant)
        and node.value.value == "secret!"
    ]

    # Then
    assert len(literal_secret_assignments) == 1


def test_current_source_when_inspected_has_no_literal_secret() -> None:
    # Given
    source = Path("app.py").read_text(encoding="utf-8")

    # When
    tree = ast.parse(source)
    literal_secrets = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and node.value == "secret!"
    ]

    # Then
    assert literal_secrets == []
