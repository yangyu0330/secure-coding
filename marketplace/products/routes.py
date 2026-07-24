"""Product CRUD, search, and image retrieval routes."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import TYPE_CHECKING, Final

from flask import (
    Blueprint,
    abort,
    current_app,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)

from marketplace.extensions import db
from marketplace.models import Product, User
from marketplace.products.forms import ProductForm, SearchInput
from marketplace.products.policy import can_manage_product
from marketplace.products.services import active_products, apply_product_form, owned_products
from marketplace.products.uploads import (
    ImageValidationError,
    parse_image,
    parse_stored_key,
    remove_product_images,
    store_image,
)

if TYPE_CHECKING:
    from werkzeug.wrappers import Response

BLUEPRINT_NAME: Final = "products"
blueprint = Blueprint(
    BLUEPRINT_NAME,
    __name__,
    url_prefix="/products",
    template_folder="../templates/products",
)


def _upload_root() -> Path:
    return Path(str(current_app.config["UPLOAD_FOLDER"]))


def _current_user() -> User:
    raw_user_id = session.get("_user_id")
    if not isinstance(raw_user_id, str):
        abort(401)
    try:
        user_id = uuid.UUID(raw_user_id)
    except ValueError:
        abort(401)
    user = db.session.get(User, user_id)
    if user is None:
        abort(401)
    return user


def _managed_product(product_id: uuid.UUID) -> Product:
    product = db.session.get(Product, product_id)
    if product is None:
        abort(404)
    if not can_manage_product(_current_user(), product):
        abort(403)
    return product


@blueprint.get("/")
def index() -> tuple[str, int] | str:
    """List active products with bounded literal search."""
    search = SearchInput.parse(request.args.get("q", ""), request.args.get("page", "1"))
    if search is None:
        return render_template("index.html", products=[], query=""), 400
    return render_template(
        "index.html",
        products=active_products(search),
        query=search.query,
        page=search.page,
    )


@blueprint.route("/create", methods=["GET", "POST"])
def create() -> Response | tuple[str, int] | str:
    """Create a listing after server-side form and image validation."""
    user = _current_user()
    if request.method == "GET":
        return render_template("form.html", product=None, errors=())
    form = ProductForm.parse(request.form)
    try:
        image = parse_image(request.files.get("image"))
    except ImageValidationError as error:
        return render_template("form.html", product=None, errors=(str(error),)), 400
    if not form.is_valid:
        return render_template("form.html", product=None, errors=form.errors), 400
    product = Product()
    product.seller_id = user.id
    apply_product_form(product, form)
    product.is_active = True
    db.session.add(product)
    db.session.commit()
    if image is not None:
        _ = store_image(_upload_root(), product.id, image)
    return redirect(url_for("products.detail", product_id=product.id))


@blueprint.get("/mine")
def mine() -> str:
    """List active and inactive products belonging to the current user."""
    return render_template("mine.html", products=owned_products(_current_user().id))


@blueprint.get("/<uuid:product_id>")
def detail(product_id: uuid.UUID) -> str:
    """Show one public active listing."""
    product = db.session.get(Product, product_id)
    if product is None or not product.is_active:
        abort(404)
    return render_template("detail.html", product=product)


@blueprint.route("/<uuid:product_id>/edit", methods=["GET", "POST"])
def edit(product_id: uuid.UUID) -> Response | tuple[str, int] | str:
    """Edit an owned listing and replace its image after database success."""
    product = _managed_product(product_id)
    if request.method == "GET":
        return render_template("form.html", product=product, errors=())
    form = ProductForm.parse(request.form)
    try:
        image = parse_image(request.files.get("image"))
    except ImageValidationError as error:
        return render_template("form.html", product=product, errors=(str(error),)), 400
    if not form.is_valid:
        return render_template("form.html", product=product, errors=form.errors), 400
    apply_product_form(product, form)
    db.session.commit()
    if image is not None:
        key = store_image(_upload_root(), product.id, image)
        remove_product_images(_upload_root(), product.id, keep=key)
    return redirect(url_for("products.detail", product_id=product.id))


@blueprint.post("/<uuid:product_id>/delete")
def delete(product_id: uuid.UUID) -> Response:
    """Soft-delete an owned listing, then remove private image files."""
    product = _managed_product(product_id)
    product.is_active = False
    db.session.commit()
    remove_product_images(_upload_root(), product.id)
    return redirect(url_for("products.mine"))


@blueprint.get("/images/<key>")
def image(key: str) -> Response:
    """Serve only validated stored keys for visible or manageable products."""
    parsed = parse_stored_key(key)
    if parsed is None:
        abort(404)
    product_id, suffix = parsed
    product = db.session.get(Product, product_id)
    visible = product is not None and product.is_active
    if not visible:
        abort(404)
    path = _upload_root() / key
    if not path.is_file():
        abort(404)
    mimetype = "image/jpeg" if suffix == "jpg" else "image/png"
    return send_file(path, mimetype=mimetype, conditional=True, max_age=3600)
