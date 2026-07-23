"""Database lifecycle CLI commands."""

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
