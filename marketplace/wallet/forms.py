"""CSRF-protected wallet transfer form."""

from flask_wtf import FlaskForm
from wtforms import HiddenField, StringField
from wtforms.validators import DataRequired, Length


def _strip_optional(value: str | None) -> str:
    return value.strip() if value is not None else ""


class TransferForm(FlaskForm):
    """Collect raw transfer values for strict parsing by the route."""

    recipient = StringField(
        "Recipient",
        filters=[_strip_optional],
        validators=[DataRequired(), Length(min=3, max=20)],
    )
    amount = StringField(
        "Demo points",
        validators=[DataRequired(), Length(min=1, max=9)],
    )
    idempotency_key = HiddenField(
        validators=[DataRequired(), Length(min=16, max=64)],
    )
