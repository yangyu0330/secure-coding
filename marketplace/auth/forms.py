"""CSRF-protected forms and typed request-boundary parsers."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

from flask_wtf import FlaskForm
from wtforms import PasswordField, StringField, TextAreaField
from wtforms.validators import DataRequired, EqualTo, Length, Regexp

USERNAME_PATTERN: Final = re.compile(r"\A[A-Za-z0-9_]{3,20}\Z", re.ASCII)
MIN_PASSWORD_LENGTH: Final = 12
MAX_PASSWORD_LENGTH: Final = 128


def strip_text(value: str | None) -> str:
    """Normalize an optional WTForms string value."""
    return "" if value is None else value.strip()


class SignupForm(FlaskForm):
    """Collect a normalized username and confirmed strong password."""

    username = StringField(
        "Username",
        filters=[strip_text],
        validators=[DataRequired(), Regexp(USERNAME_PATTERN)],
    )
    password = PasswordField("Password", validators=[DataRequired(), Length(min=12, max=128)])
    confirm = PasswordField(
        "Confirm password",
        validators=[DataRequired(), EqualTo("password"), Length(min=12, max=128)],
    )


class LoginForm(FlaskForm):
    """Collect credentials without account-specific validation messages."""

    username = StringField(
        "Username",
        filters=[strip_text],
        validators=[DataRequired(), Length(max=80)],
    )
    password = PasswordField("Password", validators=[DataRequired(), Length(max=128)])


class ReauthForm(FlaskForm):
    """Collect the current password for a recent proof."""

    current_password = PasswordField(
        "Current password", validators=[DataRequired(), Length(max=128)]
    )


class PasswordChangeForm(FlaskForm):
    """Collect current and replacement credentials."""

    current_password = PasswordField(
        "Current password", validators=[DataRequired(), Length(max=128)]
    )
    password = PasswordField("New password", validators=[DataRequired(), Length(min=12, max=128)])
    confirm = PasswordField(
        "Confirm new password",
        validators=[DataRequired(), EqualTo("password"), Length(min=12, max=128)],
    )


class BioForm(FlaskForm):
    """Collect a bounded profile biography."""

    bio = TextAreaField("Bio", validators=[Length(max=300)])


@dataclass(frozen=True, slots=True)
class SignupInput:
    """Validated account-creation input."""

    username: str
    password: str


def parse_signup(username: str, password: str, confirm: str) -> SignupInput | None:
    """Parse CLI or HTTP signup values into a typed input."""
    normalized_username = username.strip()
    valid = (
        USERNAME_PATTERN.fullmatch(normalized_username) is not None
        and MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH
        and password == confirm
    )
    return SignupInput(normalized_username, password) if valid else None
