"""Price ranking with deterministic tie breaking."""

from decimal import Decimal, InvalidOperation
from heapq import nsmallest


def money(value) -> Decimal | None:
    try:
        amount = Decimal(str(value))
        if (
            amount.is_finite()
            and 0 < amount < 10**12
            and amount == amount.quantize(Decimal(".01"))
        ):
            return amount.quantize(Decimal(".01"))
    except InvalidOperation:
        pass
    return None


def normalize(rows: list[dict]) -> list[dict]:
    unique = {}
    for row in rows:
        price = money(row.get("current_price"))
        active = bool(row.get("is_active", True))
        stock = bool(row.get("in_stock", False))
        unique[row["listing_id"]] = dict(
            row,
            current_price=price,
            is_active=active,
            in_stock=stock,
            available=bool(active and stock and price),
        )
    return list(unique.values())


def key(row: dict) -> tuple:
    return row["current_price"], row["listing_id"]


def cheapest(rows: list[dict]) -> dict | None:
    return min((r for r in rows if r["available"]), key=key, default=None)


def top_k(rows: list[dict], k: int) -> list[dict]:
    return nsmallest(k, (r for r in rows if r["available"]), key=key)


def compare(rows: list[dict], k: int) -> dict:
    best = cheapest(rows)
    ranked = sorted(rows, key=lambda r: (r["current_price"] is None, *key(r)))
    for row in ranked:
        if row["available"] and best:
            row["difference_pct"] = (
                (row["current_price"] / best["current_price"] - 1) * 100
            ).quantize(Decimal(".01"))
    return {"cheapest": best, "listings": ranked, "top": top_k(rows, k)}
