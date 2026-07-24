"""Secure interactive administrator creation command."""

from typing import Final, cast

import click
from flask import Flask
from sqlalchemy.exc import IntegrityError

from marketplace.auth.forms import parse_signup
from marketplace.extensions import db
from marketplace.models import User, UserRole

INVALID_ACCOUNT_MESSAGE: Final = "invalid username or password"
DUPLICATE_ACCOUNT_MESSAGE: Final = "account already exists"


def register_auth_cli(app: Flask) -> None:
    """Register the interactive create-admin command."""

    @app.cli.command("create-admin")
    def create_admin() -> None:
        username = cast("str", click.prompt("Username", type=str))
        password = cast("str", click.prompt("Password", hide_input=True, type=str))
        confirm = cast("str", click.prompt("Confirm password", hide_input=True, type=str))
        parsed = parse_signup(username, password, confirm)
        if parsed is None:
            raise click.ClickException(INVALID_ACCOUNT_MESSAGE)
        user = User.with_password(parsed.username, parsed.password)
        user.role = UserRole.ADMIN
        db.session.add(user)
        try:
            db.session.commit()
        except IntegrityError as error:
            db.session.rollback()
            raise click.ClickException(DUPLICATE_ACCOUNT_MESSAGE) from error
        click.echo("administrator created")
