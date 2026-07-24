"""Product persistence and bounded ORM search."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from sqlalchemy import Select, or_, select

from marketplace.extensions import db
from marketplace.models import Product

if TYPE_CHECKING:
    import uuid

    from marketplace.products.forms import ProductForm, SearchInput

PAGE_SIZE: Final = 20


class InvalidProductFormError(RuntimeError):
    """Signal an internal attempt to persist an unparsed price."""


def active_products(search: SearchInput) -> list[Product]:
    """Return one bounded page of active listings."""
    statement: Select[tuple[Product]] = select(Product).where(Product.is_active.is_(True))
    if search.query:
        escaped = (
            search.query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )
        pattern = f"%{escaped}%"
        statement = statement.where(
            or_(
                Product.title.ilike(pattern, escape="\\"),
                Product.description.ilike(pattern, escape="\\"),
            )
        )
    statement = (
        statement.order_by(Product.created_at.desc(), Product.id)
        .offset((search.page - 1) * PAGE_SIZE)
        .limit(PAGE_SIZE)
    )
    return list(db.session.execute(statement).scalars())


def owned_products(seller_id: uuid.UUID) -> list[Product]:
    """Return all listings owned by the current seller."""
    statement = (
        select(Product)
        .where(Product.seller_id == seller_id)
        .order_by(Product.created_at.desc(), Product.id)
        .limit(100)
    )
    return list(db.session.execute(statement).scalars())


def apply_product_form(product: Product, form: ProductForm) -> None:
    """Apply an already parsed form to a mutable ORM product."""
    if form.price_points is None:
        raise InvalidProductFormError
    product.title = form.title
    product.description = form.description
    product.price_points = form.price_points
