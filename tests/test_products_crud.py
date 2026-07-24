from __future__ import annotations

import importlib
import uuid
from collections.abc import Generator
from pathlib import Path

import pytest
from flask import Flask
from flask.testing import FlaskClient
from marketplace import create_app
from marketplace.config import RuntimeOverrides
from marketplace.extensions import db
from marketplace.models import Product, User, UserRole


@pytest.fixture
def products_app(tmp_path: Path) -> Generator[Flask]:
    # Given
    database_path = tmp_path / "products.sqlite"
    upload_path = tmp_path / "private-uploads"
    overrides: RuntimeOverrides = {
        "SECRET_KEY": "test-only-products-secret",
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database_path.as_posix()}",
        "TESTING": True,
    }
    app = create_app("testing", overrides)
    app.config["UPLOAD_FOLDER"] = str(upload_path)
    if "products" not in app.blueprints:
        products_module = importlib.import_module("marketplace.products")
        app.register_blueprint(products_module.blueprint)

    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def products_client(products_app: Flask) -> FlaskClient:
    return products_app.test_client()


def add_user(app: Flask, username: str, *, admin: bool = False) -> uuid.UUID:
    with app.app_context():
        user = User.with_password(username, "valid-password")
        if admin:
            user.role = UserRole.ADMIN
        db.session.add(user)
        db.session.commit()
        return user.id


def login(client: FlaskClient, user_id: uuid.UUID) -> None:
    with client.session_transaction() as client_session:
        client_session["_user_id"] = str(user_id)
        client_session["session_version"] = 1


def add_product(
    app: Flask,
    seller_id: uuid.UUID,
    *,
    title: str = "안전한 상품",
    description: str = "설명",
    active: bool = True,
) -> uuid.UUID:
    with app.app_context():
        product = Product()
        product.seller_id = seller_id
        product.title = title
        product.description = description
        product.price_points = 100
        product.is_active = active
        db.session.add(product)
        db.session.commit()
        return product.id


def test_create_when_anonymous_is_rejected(
    products_client: FlaskClient,
) -> None:
    # Given / When
    response = products_client.post(
        "/products/create",
        data={"title": "상품", "description": "설명", "price": "100"},
    )

    # Then
    assert response.status_code == 401


def test_create_when_fields_are_valid_persists_product(
    products_app: Flask,
    products_client: FlaskClient,
) -> None:
    # Given
    owner_id = add_user(products_app, "owner")
    login(products_client, owner_id)

    # When
    response = products_client.post(
        "/products/create",
        data={"title": " 새 상품 ", "description": " 상품 설명 ", "price": "1500"},
    )

    # Then
    assert response.status_code == 302
    with products_app.app_context():
        product = db.session.execute(db.select(Product)).scalar_one()
        assert (product.title, product.description, product.price_points) == (
            "새 상품",
            "상품 설명",
            1500,
        )


@pytest.mark.parametrize(
    ("title", "description", "price"),
    [
        ("", "설명", "1"),
        ("x" * 81, "설명", "1"),
        ("상품", "", "1"),
        ("상품", "x" * 2001, "1"),
        ("상품", "설명", "0"),
        ("상품", "설명", "1000000001"),
        ("상품", "설명", "1.5"),
    ],
)
def test_create_when_fields_are_invalid_returns_400_and_stores_nothing(
    products_app: Flask,
    products_client: FlaskClient,
    title: str,
    description: str,
    price: str,
) -> None:
    # Given
    owner_id = add_user(products_app, f"owner-{uuid.uuid4()}")
    login(products_client, owner_id)

    # When
    response = products_client.post(
        "/products/create",
        data={"title": title, "description": description, "price": price},
    )

    # Then
    assert response.status_code == 400
    with products_app.app_context():
        assert db.session.execute(db.select(Product)).scalars().all() == []


def test_public_views_when_product_is_hidden_do_not_disclose_it(
    products_app: Flask,
    products_client: FlaskClient,
) -> None:
    # Given
    owner_id = add_user(products_app, "hidden-owner")
    hidden_id = add_product(products_app, owner_id, title="숨김", active=False)

    # When
    list_response = products_client.get("/products/")
    detail_response = products_client.get(f"/products/{hidden_id}")

    # Then
    assert list_response.status_code == 200
    assert "숨김".encode() not in list_response.data
    assert detail_response.status_code == 404


def test_detail_when_description_contains_html_escapes_it(
    products_app: Flask,
    products_client: FlaskClient,
) -> None:
    # Given
    owner_id = add_user(products_app, "xss-owner")
    product_id = add_product(
        products_app,
        owner_id,
        description="<img src=x onerror=alert(1)>",
    )

    # When
    response = products_client.get(f"/products/{product_id}")

    # Then
    assert response.status_code == 200
    assert b"<img src=x" not in response.data
    assert b"&lt;img src=x onerror=alert(1)&gt;" in response.data


def test_manage_when_owner_lists_inactive_product(
    products_app: Flask,
    products_client: FlaskClient,
) -> None:
    # Given
    owner_id = add_user(products_app, "manager")
    add_product(products_app, owner_id, title="내 숨김", active=False)
    login(products_client, owner_id)

    # When
    response = products_client.get("/products/mine")

    # Then
    assert response.status_code == 200
    assert "내 숨김".encode() in response.data


def test_manage_when_owner_views_active_product_exposes_edit_and_delete_actions(
    products_app: Flask,
    products_client: FlaskClient,
) -> None:
    # Given
    owner_id = add_user(products_app, "action-owner")
    product_id = add_product(products_app, owner_id)
    login(products_client, owner_id)

    # When
    response = products_client.get("/products/mine")

    # Then
    body = response.get_data(as_text=True)
    assert response.status_code == 200
    assert f"/products/{product_id}/edit" in body
    assert f"/products/{product_id}/delete" in body
    assert 'name="csrf_token"' in body


@pytest.mark.parametrize("action", ["edit", "delete"])
def test_mutation_when_other_owner_guesses_uuid_returns_403(
    products_app: Flask,
    products_client: FlaskClient,
    action: str,
) -> None:
    # Given
    owner_id = add_user(products_app, "real-owner")
    attacker_id = add_user(products_app, "attacker")
    product_id = add_product(products_app, owner_id)
    login(products_client, attacker_id)
    data = {"title": "탈취", "description": "변경", "price": "1"} if action == "edit" else {}

    # When
    response = products_client.post(f"/products/{product_id}/{action}", data=data)

    # Then
    assert response.status_code == 403


def test_delete_when_owner_requests_soft_deletes_product(
    products_app: Flask,
    products_client: FlaskClient,
) -> None:
    # Given
    owner_id = add_user(products_app, "deleter")
    product_id = add_product(products_app, owner_id)
    login(products_client, owner_id)

    # When
    response = products_client.post(f"/products/{product_id}/delete")

    # Then
    assert response.status_code == 302
    with products_app.app_context():
        stored_product = db.session.get(Product, product_id)
        assert stored_product is not None
        assert stored_product.is_active is False


def test_authorization_policy_when_admin_or_owner_is_allowed(
    products_app: Flask,
) -> None:
    # Given
    owner_id = add_user(products_app, "policy-owner")
    admin_id = add_user(products_app, "policy-admin", admin=True)
    product_id = add_product(products_app, owner_id)
    policy_module = importlib.import_module("marketplace.products.policy")

    # When / Then
    with products_app.app_context():
        product = db.session.get(Product, product_id)
        owner = db.session.get(User, owner_id)
        admin = db.session.get(User, admin_id)
        assert policy_module.can_manage_product(owner, product) is True
        assert policy_module.can_manage_product(admin, product) is True


def test_search_when_query_contains_metacharacters_is_safe_and_escaped(
    products_app: Flask,
    products_client: FlaskClient,
) -> None:
    # Given
    owner_id = add_user(products_app, "search-owner")
    add_product(products_app, owner_id, title="<script>alert(1)</script> %_'\"")
    query = "  %_'\";<script>  "

    # When
    response = products_client.get("/products/", query_string={"q": query})

    # Then
    assert response.status_code == 200
    assert b"<script>" not in response.data
    assert b"&lt;script&gt;" in response.data
    with products_app.app_context():
        assert db.session.execute(db.select(Product)).scalars().one().is_active is True


def test_search_when_query_exceeds_100_characters_returns_400(
    products_client: FlaskClient,
) -> None:
    # Given / When
    response = products_client.get("/products/", query_string={"q": "x" * 101})

    # Then
    assert response.status_code == 400
