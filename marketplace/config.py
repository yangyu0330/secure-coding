"""Environment configuration with fail-closed secret handling."""

from __future__ import annotations

import os
from dataclasses import dataclass
from enum import StrEnum, unique
from typing import Final, TypedDict, override

DEFAULT_DATABASE_URI: Final = "sqlite:///marketplace.db"
TEST_DATABASE_URI: Final = "sqlite:///:memory:"


@unique
class Environment(StrEnum):
    """Supported deployment environments."""

    DEVELOPMENT = "development"
    TESTING = "testing"
    PRODUCTION = "production"


class RuntimeOverrides(TypedDict, total=False):
    """Explicit, typed factory overrides used by tests and tooling."""

    SECRET_KEY: str
    SQLALCHEMY_DATABASE_URI: str
    TESTING: bool


@dataclass(frozen=True, slots=True)
class ConfigError(RuntimeError):
    """Raised when deployment configuration violates a security invariant."""

    detail: str

    @override
    def __str__(self) -> str:
        return self.detail


def parse_environment(raw: str | None) -> Environment:
    """Parse an environment name at the process boundary."""
    selected = raw or Environment.DEVELOPMENT.value
    try:
        return Environment(selected.lower())
    except ValueError as error:
        raise ConfigError(detail="APP_ENV must be development, testing, or production") from error


def build_config(
    environment: Environment, overrides: RuntimeOverrides | None = None
) -> RuntimeOverrides:
    """Build the small typed subset later applied to Flask configuration."""
    values: RuntimeOverrides = {
        "SQLALCHEMY_DATABASE_URI": os.getenv("DATABASE_URL", DEFAULT_DATABASE_URI),
        "TESTING": environment is Environment.TESTING,
    }
    secret = os.getenv("SECRET_KEY")
    if overrides is not None:
        if environment is Environment.PRODUCTION and "SECRET_KEY" in overrides:
            raise ConfigError(detail="SECRET_KEY must come from the environment in production")
        values.update(overrides)
        if environment is Environment.TESTING:
            secret = overrides.get("SECRET_KEY", secret)
    if not secret:
        raise ConfigError(detail="SECRET_KEY is required")
    values["SECRET_KEY"] = secret
    return values
