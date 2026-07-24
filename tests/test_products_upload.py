from __future__ import annotations

import io
import uuid
from pathlib import Path

import pytest
from flask import Flask
from flask.testing import FlaskClient
from marketplace.extensions import db
from marketplace.models import Product, User
from PIL import Image
from PIL.PngImagePlugin import PngInfo

pytest_plugins = ("tests.test_products_crud",)


def add_user(app: Flask, username: str) -> uuid.UUID:
    with app.app_context():
        user = User.with_password(username, "valid-password")
        db.session.add(user)
        db.session.commit()
        return user.id


def login(client: FlaskClient, user_id: uuid.UUID) -> None:
    with client.session_transaction() as client_session:
        client_session["_user_id"] = str(user_id)
        client_session["session_version"] = 1


def png_bytes(
    *,
    width: int = 8,
    height: int = 8,
    metadata: bool = False,
) -> bytes:
    output = io.BytesIO()
    image = Image.new("RGB", (width, height), "red")
    png_info = None
    if metadata:
        png_info = PngInfo()
        png_info.add_text("Comment", "secret metadata")
    image.save(output, "PNG", pnginfo=png_info)
    return output.getvalue()


def jpeg_bytes_with_exif() -> bytes:
    output = io.BytesIO()
    image = Image.new("RGB", (8, 4), "blue")
    exif = Image.Exif()
    exif[274] = 6
    exif[315] = "private author"
    image.save(output, "JPEG", exif=exif)
    return output.getvalue()


def upload_dir(app: Flask) -> Path:
    return Path(app.config["UPLOAD_FOLDER"])


def test_upload_when_png_is_valid_stores_clean_canonical_image(
    products_app: Flask,
    products_client: FlaskClient,
) -> None:
    # Given
    owner_id = add_user(products_app, "image-owner")
    login(products_client, owner_id)

    # When
    response = products_client.post(
        "/products/create",
        data={
            "title": "이미지 상품",
            "description": "설명",
            "price": "100",
            "image": (io.BytesIO(png_bytes(metadata=True)), "../../original.gif"),
        },
        content_type="multipart/form-data",
    )

    # Then
    assert response.status_code == 302
    stored = list(upload_dir(products_app).iterdir())
    assert len(stored) == 1
    assert stored[0].suffix == ".png"
    assert "original" not in stored[0].name
    with Image.open(stored[0]) as clean:
        assert clean.format == "PNG"
        assert clean.info == {}
        assert clean.getexif() == {}


def test_upload_when_jpeg_has_exif_applies_orientation_and_removes_metadata(
    products_app: Flask,
    products_client: FlaskClient,
) -> None:
    # Given
    owner_id = add_user(products_app, "jpeg-owner")
    login(products_client, owner_id)

    # When
    response = products_client.post(
        "/products/create",
        data={
            "title": "JPEG 상품",
            "description": "설명",
            "price": "100",
            "image": (io.BytesIO(jpeg_bytes_with_exif()), "fake.png", "image/png"),
        },
        content_type="multipart/form-data",
    )

    # Then
    assert response.status_code == 302
    stored = list(upload_dir(products_app).iterdir())
    assert stored[0].suffix == ".jpg"
    with Image.open(stored[0]) as clean:
        assert clean.size == (4, 8)
        assert clean.getexif() == {}


@pytest.mark.parametrize(
    ("payload", "filename", "content_type"),
    [
        (b"not an image", "renamed.png", "image/png"),
        (png_bytes() + b"<script>polyglot</script>", "polyglot.png", "image/png"),
        (png_bytes()[:20], "truncated.png", "image/png"),
    ],
)
def test_upload_when_image_is_invalid_returns_400_and_stores_nothing(
    products_app: Flask,
    products_client: FlaskClient,
    payload: bytes,
    filename: str,
    content_type: str,
) -> None:
    # Given
    owner_id = add_user(products_app, filename)
    login(products_client, owner_id)

    # When
    response = products_client.post(
        "/products/create",
        data={
            "title": "상품",
            "description": "설명",
            "price": "100",
            "image": (io.BytesIO(payload), filename, content_type),
        },
        content_type="multipart/form-data",
    )

    # Then
    assert response.status_code == 400
    assert not upload_dir(products_app).exists() or list(upload_dir(products_app).iterdir()) == []
    with products_app.app_context():
        assert db.session.execute(db.select(Product)).scalars().all() == []


def test_upload_when_payload_exceeds_three_mib_returns_400(
    products_app: Flask,
    products_client: FlaskClient,
) -> None:
    # Given
    owner_id = add_user(products_app, "oversize-owner")
    login(products_client, owner_id)
    payload = b"\x89PNG\r\n\x1a\n" + b"x" * (3 * 1024 * 1024)

    # When
    response = products_client.post(
        "/products/create",
        data={
            "title": "상품",
            "description": "설명",
            "price": "100",
            "image": (io.BytesIO(payload), "large.png"),
        },
        content_type="multipart/form-data",
    )

    # Then
    assert response.status_code == 400
    assert not upload_dir(products_app).exists()


def test_upload_when_pixel_count_exceeds_ceiling_returns_400(
    products_app: Flask,
    products_client: FlaskClient,
) -> None:
    # Given
    owner_id = add_user(products_app, "bomb-owner")
    login(products_client, owner_id)

    # When
    response = products_client.post(
        "/products/create",
        data={
            "title": "상품",
            "description": "설명",
            "price": "100",
            "image": (io.BytesIO(png_bytes(width=4000, height=4000)), "bomb.png"),
        },
        content_type="multipart/form-data",
    )

    # Then
    assert response.status_code == 400
    assert not upload_dir(products_app).exists()


def test_image_route_when_key_has_path_traversal_returns_404(
    products_client: FlaskClient,
) -> None:
    # Given / When
    response = products_client.get("/products/images/..%2F..%2Fsecret.png")

    # Then
    assert response.status_code == 404


def test_image_route_when_product_is_active_returns_image(
    products_app: Flask,
    products_client: FlaskClient,
) -> None:
    # Given
    owner_id = add_user(products_app, "serve-owner")
    login(products_client, owner_id)
    create_response = products_client.post(
        "/products/create",
        data={
            "title": "상품",
            "description": "설명",
            "price": "100",
            "image": (io.BytesIO(png_bytes()), "anything.txt", "text/plain"),
        },
        content_type="multipart/form-data",
    )
    location = create_response.headers["Location"]
    product_id = location.rsplit("/", maxsplit=1)[-1]

    # When
    response = products_client.get(f"/products/images/{product_id}.png")

    # Then
    assert response.status_code == 200
    assert response.mimetype == "image/png"


def test_upload_folder_when_resolved_is_outside_static_root(products_app: Flask) -> None:
    # Given
    assert products_app.static_folder is not None
    static_root = Path(products_app.static_folder).resolve()

    # When
    private_root = upload_dir(products_app).resolve()

    # Then
    assert not private_root.is_relative_to(static_root)
