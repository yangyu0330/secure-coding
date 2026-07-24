"""Authentication and user-profile HTTP routes."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from marketplace.auth.forms import (
    BioForm,
    LoginForm,
    PasswordChangeForm,
    ReauthForm,
    SignupForm,
)
from marketplace.auth.policies import (
    active_login_required,
    recent_reauth_required,
    session_user,
)
from marketplace.auth.rate_limit import IpRateLimiter
from marketplace.auth.services import (
    auth_now,
    authenticate,
    change_password,
    establish_session,
    record_reauthentication,
)
from marketplace.extensions import db
from marketplace.models import User, normalize_username

if TYPE_CHECKING:
    import uuid

    from flask.blueprints import BlueprintSetupState
    from flask.typing import ResponseReturnValue

MAX_SEARCH_QUERY_LENGTH: Final = 20
auth_bp = Blueprint("auth", __name__)


@auth_bp.record_once
def initialize_auth(state: BlueprintSetupState) -> None:
    """Attach one bounded limiter to the application."""
    state.app.extensions.setdefault("auth_ip_limiter", IpRateLimiter())


@auth_bp.route("/auth/signup", methods=["GET", "POST"])
def signup() -> ResponseReturnValue:
    """Create a user without disclosing duplicate-account details."""
    form = SignupForm()
    if form.validate_on_submit():
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        user = User.with_password(username, password)
        db.session.add(user)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("account_unavailable", "error")
            return render_template("auth/signup.html", form=form)
        flash("account_created", "success")
        return redirect(url_for("auth.login"))
    if request.method == "POST":
        flash("invalid_input", "error")
    return render_template("auth/signup.html", form=form)


@auth_bp.route("/auth/login", methods=["GET", "POST"])
def login() -> ResponseReturnValue:
    """Authenticate with generic failures and bounded IP attempts."""
    form = LoginForm()
    if form.validate_on_submit():
        ip_address = request.remote_addr or "unknown"
        limiter = _limiter()
        now = auth_now()
        if limiter.allows(ip_address, now):
            username = request.form.get("username", "")
            password = request.form.get("password", "")
            user = authenticate(username, password)
            if user is not None:
                limiter.clear(ip_address)
                establish_session(user)
                return redirect(url_for("auth.profile", user_id=user.id))
            limiter.record_failure(ip_address, now)
        flash("invalid_credentials", "error")
    elif request.method == "POST":
        flash("invalid_credentials", "error")
    return render_template("auth/login.html", form=form)


@auth_bp.post("/auth/logout")
@active_login_required
def logout() -> ResponseReturnValue:
    """End the current session through a CSRF-protected POST."""
    session.clear()
    flash("signed_out", "success")
    return redirect(url_for("auth.login"))


@auth_bp.route("/auth/reauth", methods=["GET", "POST"])
@active_login_required
def reauth() -> ResponseReturnValue:
    """Bind a current-password proof to server and session state."""
    user = session_user()
    if user is None:
        return redirect(url_for("auth.login"))
    form = ReauthForm()
    if form.validate_on_submit():
        current_password = request.form.get("current_password", "")
        if user.verify_password(current_password):
            record_reauthentication(user)
            return redirect(url_for("auth.change_password_route"))
        flash("invalid_credentials", "error")
    return render_template("auth/reauth.html", form=form)


@auth_bp.route("/auth/password", methods=["GET", "POST"])
@recent_reauth_required
def change_password_route() -> ResponseReturnValue:
    """Change a password after both recent proof and current-password checks."""
    user = session_user()
    if user is None:
        return redirect(url_for("auth.login"))
    form = PasswordChangeForm()
    if form.validate_on_submit():
        current_password = request.form.get("current_password", "")
        password = request.form.get("password", "")
        if not user.verify_password(current_password):
            flash("invalid_credentials", "error")
            return render_template("auth/password.html", form=form)
        change_password(user, password)
        flash("password_changed", "success")
        return redirect(url_for("auth.profile", user_id=user.id))
    if request.method == "POST":
        flash("invalid_input", "error")
    return render_template("auth/password.html", form=form)


@auth_bp.get("/users/search")
def search_users() -> ResponseReturnValue:
    """Search normalized usernames with a bounded result set."""
    query = request.args.get("q", "").strip()
    users: list[User] = []
    if 1 <= len(query) <= MAX_SEARCH_QUERY_LENGTH:
        normalized = normalize_username(query)
        users = list(
            db.session.scalars(
                select(User)
                .where(User.normalized_username.contains(normalized))
                .order_by(User.normalized_username)
                .limit(20)
            )
        )
    return render_template("users/search.html", users=users, query=query)


@auth_bp.get("/users/<uuid:user_id>")
def profile(user_id: uuid.UUID) -> ResponseReturnValue:
    """Render a public user profile."""
    user = db.get_or_404(User, user_id)
    return render_template("users/profile.html", profile_user=user)


@auth_bp.route("/users/<uuid:user_id>/edit", methods=["GET", "POST"])
@active_login_required
def edit_profile(user_id: uuid.UUID) -> ResponseReturnValue:
    """Allow only the profile owner to edit a bounded biography."""
    user = session_user()
    if user is None:
        return redirect(url_for("auth.login"))
    if user.id != user_id:
        abort(403)
    form = BioForm(obj=user)
    if form.validate_on_submit():
        user.bio = form.bio.data or ""
        db.session.commit()
        flash("profile_updated", "success")
        return redirect(url_for("auth.profile", user_id=user.id))
    return render_template("users/edit.html", form=form, profile_user=user)


def _limiter() -> IpRateLimiter:
    limiter = current_app.extensions.get("auth_ip_limiter")
    if isinstance(limiter, IpRateLimiter):
        return limiter
    configured = IpRateLimiter()
    current_app.extensions["auth_ip_limiter"] = configured
    return configured
