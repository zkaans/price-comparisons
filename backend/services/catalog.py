from decimal import Decimal

from backend.algorithms.prices import cheapest, compare, normalize
from backend.core.errors import Problem, required
from backend.core.meta import BaseService, register_service, timed


@register_service
class ProductService(BaseService):
    service_id = "products"

    def find(self, pid: int) -> dict:
        row = self.repo.get_product_by_id(pid)
        return required(row if row and row.get("is_active", True) else None, "Product")

    def offers(self, pid: int) -> list[dict]:
        return normalize(self.repo.get_product_prices(pid))

    @timed
    def prices(self, pid: int, k: int) -> dict:
        self.find(pid)
        return compare(self.offers(pid), k)

    @staticmethod
    def summarize(product: dict, best: dict | None) -> dict:
        return dict(
            product,
            cheapest=best,
            min_price=best["current_price"] if best else None,
            available=bool(best),
        )

    def detail(self, pid: int) -> dict:
        product = self.find(pid)
        result = compare(self.offers(pid), 1)
        return dict(
            self.summarize(product, result["cheapest"]), listings=result["listings"]
        )

    def import_live(self, body) -> dict:
        offers = [
            {
                "store": o.store.strip(),
                "price": o.price,
                "url": str(o.url),
            }
            for o in body.offers
        ]
        product = self.repo.import_live_product(
            body.name.strip(),
            body.category_id,
            body.brand.strip(),
            str(body.image_url) if body.image_url else None,
            offers,
        )
        return self.detail(product["id"])

    def history(self, pid: int, days: int) -> list[dict]:
        self.find(pid)
        return sorted(
            self.repo.get_price_history(pid, days), key=lambda p: p["recorded_at"]
        )

    def search(
        self,
        search: str,
        category_id: int | None,
        brand: str,
        min_price: Decimal | None,
        max_price: Decimal | None,
        sort_by: str,
        page: int,
        page_size: int,
    ) -> dict:
        if min_price is not None and max_price is not None and min_price > max_price:
            raise Problem(400, "Inverted price range")
        result = []
        for p in self.repo.get_products():
            if not p.get("is_active", True) or (
                category_id and category_id != p["category_id"]
            ):
                continue
            if brand and p["brand"].casefold() != brand.casefold():
                continue
            if (
                search.strip().casefold()
                not in " ".join([p["name"], p["brand"], p["model_code"]]).casefold()
            ):
                continue
            row = self.summarize(p, cheapest(self.offers(p["id"])))
            price = row["min_price"]
            if min_price is not None and (price is None or price < min_price):
                continue
            if max_price is not None and (price is None or price > max_price):
                continue
            result.append(row)
        result.sort(key=lambda p: p["id"])
        if sort_by == "name":
            result.sort(key=lambda p: p["name"].casefold())
        if sort_by.startswith("price"):
            direction = -1 if sort_by == "price_desc" else 1
            result.sort(
                key=lambda p: (not p["available"], direction * (p["min_price"] or 0))
            )
        start = (page - 1) * page_size
        return {
            "items": result[start : start + page_size],
            "total": len(result),
            "page": page,
            "page_size": page_size,
        }
