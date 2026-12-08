"""Pagination and safe sorting parameter parsing for list endpoints."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping

from app.api.validation import parse_positive_int

DEFAULT_PAGE = 1
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100
_VALID_SORT_ORDERS = frozenset({"asc", "desc"})


@dataclass(frozen=True)
class PaginationParams:
    page: int
    page_size: int
    sort_by: str | None = None
    sort_order: str = "desc"

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


def parse_pagination_params(
    args: Mapping[str, str],
    *,
    allowed_sort_fields: Iterable[str] | None = None,
    default_sort: str | None = None,
    default_sort_order: str = "desc",
    default_page_size: int = DEFAULT_PAGE_SIZE,
    max_page_size: int = MAX_PAGE_SIZE,
) -> PaginationParams:
    """Parse and validate page, page_size, sort_by, and sort_order query args."""
    page = parse_positive_int(args.get("page"), "page", default=DEFAULT_PAGE)
    page_size = parse_positive_int(
        args.get("page_size"),
        "page_size",
        default=default_page_size,
        maximum=max_page_size,
    )

    sort_order_raw = args.get("sort_order")
    sort_order = (
        sort_order_raw.strip().lower()
        if isinstance(sort_order_raw, str) and sort_order_raw.strip()
        else default_sort_order.lower()
    )
    if sort_order not in _VALID_SORT_ORDERS:
        raise ValueError("sort_order must be 'asc' or 'desc'")

    sort_by_raw = args.get("sort_by")
    sort_by = (
        sort_by_raw.strip()
        if isinstance(sort_by_raw, str) and sort_by_raw.strip()
        else default_sort
    )
    if sort_by is not None and allowed_sort_fields is not None:
        allowed = set(allowed_sort_fields)
        if sort_by not in allowed:
            raise ValueError(f"Unsupported sort_by field: {sort_by}")

    return PaginationParams(
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        sort_order=sort_order,
    )

