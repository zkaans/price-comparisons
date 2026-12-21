from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import PositiveInt

from backend.core.dependencies import get_current_user, service
from backend.core.errors import Problem
from backend.schemas import Category, Comparison, Detail, LiveImport, Page, Point, User
from backend.services.catalog import ProductService

router = APIRouter()
products = service("products")


@router.get("/categories", tags=["Categories"])
def categories(s: ProductService = products) -> list[Category]:
    """Return category IDs for search controls."""
    return s.repo.get_categories()


@router.get("/products", tags=["Products"])
def search(
    search: str = Query("", max_length=150),
    category_id: PositiveInt | None = None,
    brand: str = Query("", max_length=80),
    min_price: Decimal | None = Query(None, ge=0, max_digits=14, decimal_places=2),
    max_price: Decimal | None = Query(None, ge=0, max_digits=14, decimal_places=2),
    sort_by: Literal["id", "name", "price_asc", "price_desc"] = "id",
    page: PositiveInt = 1,
    page_size: int = Query(20, ge=1, le=100),
    s: ProductService = products,
) -> Page:
    """Combine text, exact brand, category and inclusive minimum offer bounds."""
    return s.search(
        search, category_id, brand, min_price, max_price, sort_by, page, page_size
    )


@router.get("/products/{product_id}", tags=["Products"])
def detail(product_id: PositiveInt, s: ProductService = products) -> Detail:
    """Return specifications and store offers, including stock flags."""
    return s.detail(product_id)


@router.get("/products/{product_id}/prices", tags=["Products"])
def prices(
    product_id: PositiveInt,
    k: int = Query(3, ge=1, le=100),
    s: ProductService = products,
) -> Comparison:
    """Compare all offers and rank the cheapest K eligible stores' listings."""
    return s.prices(product_id, k)


@router.get("/products/{product_id}/history", tags=["Products"])
def history(
    product_id: PositiveInt,
    days: int = Query(30, ge=1, le=3650),
    s: ProductService = products,
) -> list[Point]:
    """Return chronological observations grouped by listing on the client."""
    return s.history(product_id, days)


@router.get("/live-search", tags=["Products"])
def live_search(q: str = Query(..., min_length=2, max_length=150)) -> dict:
    """Run live Google Shopping TR search via scraper module."""
    from scraper.services.comparison_service import PriceComparisonService

    try:
        return PriceComparisonService().search(q)
    except ValueError as exc:
        raise Problem(503, f"Live search unavailable: {exc}") from None
    except Exception as exc:
        raise Problem(503, f"Live search failed: {exc}") from None


@router.post("/products/import-live", tags=["Products"], status_code=201)
def import_live(
    body: LiveImport,
    _user: User = Depends(get_current_user),
    s: ProductService = products,
) -> Detail:
    """Save a live-search product and its store offers into the catalog."""
    return s.import_live(body)
