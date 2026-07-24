"""Authenticated wallet HTTP routes."""

from __future__ import annotations

import secrets
from typing import TYPE_CHECKING

from flask import Blueprint, flash, redirect, render_template, request, url_for

from marketplace.auth.policies import (
    active_login_required,
    recent_reauth_required,
    session_user,
)
from marketplace.wallet.forms import TransferForm
from marketplace.wallet.services import (
    InvalidTransferInput,
    TransferCommand,
    list_transfer_history,
    parse_transfer_request,
    result_message,
    transfer_points,
)

wallet_bp = Blueprint("wallet", __name__)

if TYPE_CHECKING:
    from flask.typing import ResponseReturnValue


@wallet_bp.get("/wallet")
@active_login_required
def history() -> ResponseReturnValue:
    """Render only the current user's sent and received ledger entries."""
    user = session_user()
    if user is None:
        return redirect(url_for("auth.login"))
    return render_template(
        "wallet/history.html",
        balance=user.point_balance,
        transfers=list_transfer_history(user.id),
    )


@wallet_bp.get("/wallet/transfer")
@recent_reauth_required
def transfer_form() -> ResponseReturnValue:
    """Render a fresh idempotent transfer form without mutating state."""
    if session_user() is None:
        return redirect(url_for("auth.login"))
    form = TransferForm()
    form.idempotency_key.data = secrets.token_urlsafe(24)
    return render_template("wallet/transfer.html", form=form)


@wallet_bp.post("/wallet/transfers")
@recent_reauth_required
def create_transfer() -> ResponseReturnValue:
    """Parse and execute one CSRF-protected transfer, then redirect."""
    user = session_user()
    if user is None:
        return redirect(url_for("auth.login"))
    form = TransferForm()
    if not form.validate_on_submit():
        flash("invalid_transfer", "error")
        return redirect(url_for("wallet.transfer_form"))
    parsed = parse_transfer_request(
        request.form.get("recipient", ""),
        request.form.get("amount", ""),
        request.form.get("idempotency_key", ""),
    )
    match parsed:
        case InvalidTransferInput():
            flash("invalid_transfer", "error")
            return redirect(url_for("wallet.transfer_form"))
        case TransferCommand():
            message, category = result_message(transfer_points(user.id, parsed))
            flash(message, category)
            return redirect(url_for("wallet.history"))
