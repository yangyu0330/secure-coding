"""Product ownership authorization policy."""

from marketplace.models import Product, User, UserRole


def can_manage_product(user: User, product: Product) -> bool:
    """Allow a listing owner or administrator to manage a product."""
    return user.id == product.seller_id or user.role is UserRole.ADMIN
