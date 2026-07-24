"""Typed parsing for product form and search inputs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Self

if TYPE_CHECKING:
    from werkzeug.datastructures import MultiDict

MAX_DESCRIPTION_LENGTH: Final = 2_000
MAX_PRICE_POINTS: Final = 1_000_000_000
MAX_QUERY_LENGTH: Final = 100
MAX_TITLE_LENGTH: Final = 80


@dataclass(frozen=True, slots=True)
class ProductForm:
    """Parsed product fields with boundary validation errors."""

    title: str
    description: str
    price_points: int | None
    errors: tuple[str, ...]

    @classmethod
    def parse(cls, form: MultiDict[str, str]) -> Self:
        """Parse untrusted form values exactly once."""
        title = form.get("title", "").strip()
        description = form.get("description", "").strip()
        raw_price = form.get("price", "").strip()
        errors: list[str] = []

        if not 1 <= len(title) <= MAX_TITLE_LENGTH:
            errors.append("title")
        if not 1 <= len(description) <= MAX_DESCRIPTION_LENGTH:
            errors.append("description")
        try:
            price_points = int(raw_price)
        except ValueError:
            price_points = None
            errors.append("price")
        if price_points is not None and not 1 <= price_points <= MAX_PRICE_POINTS:
            errors.append("price")
            price_points = None
        return cls(
            title=title,
            description=description,
            price_points=price_points,
            errors=tuple(errors),
        )

    @property
    def is_valid(self) -> bool:
        """Return whether all fields crossed the boundary successfully."""
        return not self.errors


@dataclass(frozen=True, slots=True)
class SearchInput:
    """Bounded search and pagination input."""

    query: str
    page: int

    @classmethod
    def parse(cls, raw_query: str, raw_page: str) -> Self | None:
        """Return a bounded search request or None for invalid input."""
        query = raw_query.strip()
        if len(query) > MAX_QUERY_LENGTH:
            return None
        try:
            page = int(raw_page)
        except ValueError:
            return None
        if page < 1:
            return None
        return cls(query=query, page=page)
