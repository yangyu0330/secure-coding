"""데이터베이스 생명주기 CLI 명령."""

import click
from flask import Flask

from marketplace.extensions import db


def register_cli(app: Flask) -> None:
    """Register the marketplace command group."""

    @app.cli.group("marketplace")
    def marketplace_group() -> None:
        pass

    @marketplace_group.command("create-schema")
    def create_schema() -> None:
        db.create_all()
        click.echo("schema created")
