from __future__ import annotations

from datetime import UTC, datetime

from flask import Flask
from marketplace.extensions import db
from marketplace.models import User, UserRole


def test_factory_when_created_registers_every_required_feature(app: Flask) -> None:
    # Given
    expected_endpoints = {
        "auth.signup",
        "auth.login",
        "auth.profile",
        "products.index",
        "products.create",
        "chat.index",
        "wallet.history",
        "wallet.create_transfer",
        "moderation.new_report",
        "admin.report_list",
    }

    # When
    actual_endpoints = {rule.endpoint for rule in app.url_map.iter_rules()}

    # Then
    assert expected_endpoints <= actual_endpoints


def test_factory_when_anonymous_exposes_public_and_protects_private_routes(
    app: Flask,
) -> None:
    # Given
    client = app.test_client()

    # When
    public_statuses = {
        "/": client.get("/").status_code,
        "/health": client.get("/health").status_code,
        "/auth/signup": client.get("/auth/signup").status_code,
        "/auth/login": client.get("/auth/login").status_code,
        "/products/": client.get("/products/").status_code,
        "/users/search": client.get("/users/search").status_code,
    }
    private_statuses = {
        "/chat": client.get("/chat").status_code,
        "/wallet": client.get("/wallet").status_code,
        "/reports/new": client.get("/reports/new").status_code,
        "/admin/reports": client.get("/admin/reports").status_code,
    }

    # Then
    assert set(public_statuses.values()) == {200}
    assert private_statuses["/chat"] == 401
    assert private_statuses["/wallet"] == 302
    assert private_statuses["/reports/new"] == 302
    assert private_statuses["/admin/reports"] == 403


def test_factory_when_browser_requests_unknown_page_returns_safe_error(
    app: Flask,
) -> None:
    # Given
    client = app.test_client()

    # When
    response = client.get("/does-not-exist")

    # Then
    assert response.status_code == 404
    assert b"Traceback" not in response.data
    assert b"SECRET_KEY" not in response.data


def test_required_flow_when_two_users_exist_reaches_every_user_surface(
    app: Flask,
) -> None:
    # Given
    client = app.test_client()
    other_client = app.test_client()
    credential = "Long-password-123"
    signup = {
        "password": credential,
        "confirm": credential,
    }
    assert client.post(
        "/auth/signup",
        data={"username": "Alice", **signup},
    ).status_code == 302
    assert other_client.post(
        "/auth/signup",
        data={"username": "Bob", **signup},
    ).status_code == 302
    with app.app_context():
        bob = db.session.scalar(
            db.select(User).where(User.normalized_username == "bob"),
        )
        assert bob is not None
        bob_id = bob.id

    # When
    login = client.post(
        "/auth/login",
        data={"username": "Alice", "password": credential},
    )
    create_product = client.post(
        "/products/create",
        data={
            "title": "Desk lamp",
            "description": "A tested second-hand lamp.",
            "price": "12000",
        },
    )
    search = client.get("/products/?q=lamp")
    chat = client.get("/chat")
    report_form = client.get("/reports/new")
    reauthenticate = client.post(
        "/auth/reauth",
        data={"current_password": credential},
    )
    wallet = client.get("/wallet")
    transfer_form = client.get("/wallet/transfer")
    report = client.post(
        "/reports",
        data={
            "target_type": "USER",
            "target_id": str(bob_id),
            "reason": "거래 과정에서 확인이 필요한 구체적인 신고 내용입니다.",
        },
    )
    logout = client.post("/auth/logout")

    # Then
    assert login.status_code == 302
    assert create_product.status_code == 302
    assert search.status_code == 200
    assert b"Desk lamp" in search.data
    assert chat.status_code == 200
    assert report_form.status_code == 200
    assert reauthenticate.status_code == 302
    assert wallet.status_code == 200
    assert transfer_form.status_code == 200
    assert report.status_code == 302
    assert logout.status_code == 302


def test_admin_when_recently_reauthenticated_can_open_every_management_list(
    app: Flask,
) -> None:
    # Given
    now = datetime.now(UTC).replace(tzinfo=None)
    with app.app_context():
        admin = User.with_password("Admin", "Long-password-123")
        admin.role = UserRole.ADMIN
        admin.reauthenticated_at = now
        db.session.add(admin)
        db.session.commit()
        admin_id = admin.id
        session_version = admin.session_version
    client = app.test_client()
    with client.session_transaction() as browser_session:
        browser_session["_user_id"] = str(admin_id)
        browser_session["_fresh"] = True
        browser_session["session_version"] = session_version
        browser_session["reauthenticated_at"] = now.isoformat()
        browser_session["reauth_session_version"] = session_version

    # When
    responses = (
        client.get("/admin/reports"),
        client.get("/admin/users"),
        client.get("/admin/products"),
    )

    # Then
    assert tuple(response.status_code for response in responses) == (200, 200, 200)
