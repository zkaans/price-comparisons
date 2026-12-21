"""Small development store. Every public operation owns a critical section."""

from copy import deepcopy
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from functools import wraps
from itertools import count
from threading import RLock
from uuid import uuid4

from backend.algorithms.prices import cheapest, normalize
from backend.core.errors import Problem, required
from backend.core.security import hasher


def now():
    return datetime.now(UTC)


def atomic(method):
    @wraps(method)
    def locked(self, *args, **kwargs):
        with self._lock:
            return deepcopy(method(self, *args, **kwargs))

    return locked


class MockRepository:
    """Return snapshots so callers cannot mutate shared state after unlock."""

    def __init__(self, password: str):
        self._lock = RLock()
        self._ids = count(1)
        self._users = {}
        self._orders = {}
        self._alerts = {}
        self._products = {}
        self._offers = {}
        self._history = []
        self._categories = dict(
            enumerate(
                ["Elektronik", "Telefon", "Bilgisayar", "Ev & Yaşam", "Moda", "Oyun"], 1
            )
        )
        self.create_user("admin@example.com", hasher.hash(password))
        self._users[1]["role"] = "admin"
        self.create_user("demo@example.com", hasher.hash(password))
        stores = ["Teknosa", "MediaMarkt", "Amazon", "Hepsiburada", "Vatan"]
        data = [
            ("iPhone 17", "Apple", 2, 64999, 1),
            ("Samsung Galaxy S25", "Samsung", 2, 52999, 2),
            ("MacBook Air M4", "Apple", 3, 49999, 3),
            ("PlayStation 5", "Sony", 6, 27999, 4),
            ("Samsung Galaxy Tab S10", "Samsung", 1, 31999, 5),
            ("MacBook Pro M4", "Apple", 3, 89999, 1),
        ]
        for pid, (name, brand, category, price, store) in enumerate(data, 1):
            self._products[pid] = {
                "id": pid,
                "name": name,
                "brand": brand,
                "category_id": category,
                "category": self._categories[category],
                "model_code": f"DEMO-{pid}",
                "specs": {"warranty_months": 24},
                "description": f"{name} • Örnek ürün",
                "is_active": True,
            }
            for index, delta in enumerate([1500, 0, -2000]):
                lid = pid * 10 + index + 1
                sid = (store - index) % 5 + 1
                self._offers[lid] = {
                    "listing_id": lid,
                    "product_id": pid,
                    "store_id": sid,
                    "store": stores[sid - 1],
                    "current_price": Decimal(price + delta),
                    "in_stock": index != 2,
                    "is_active": True,
                    "url": f"https://example.com/{lid}",
                }
                for days in (40, 10, 1, 0):
                    self._record(
                        lid,
                        Decimal(price + delta + days * 50),
                        now() - timedelta(days=days),
                    )
        self.create_order(2, [{"listing_id": 12, "quantity": 1}])
        self.create_alert(2, 2, Decimal(40000))

    def _record(self, lid, price, stamp):
        row = self._offers[lid]
        self._history.append(
            {
                "product_id": row["product_id"],
                "store": row["store"],
                "listing_id": lid,
                "recorded_at": stamp,
                "price": price,
            }
        )

    @atomic
    def create_user(self, email: str, password_hash: str) -> dict:
        if self.get_user_by_email(email):
            raise Problem(409, "Email already exists")
        uid = next(self._ids)
        self._users[uid] = {
            "id": uid,
            "email": email,
            "password_hash": password_hash,
            "role": "user",
            "full_name": None,
        }
        return self._users[uid]

    @atomic
    def update_user_profile(self, user_id: int, full_name: str) -> dict:
        user = required(self._users.get(user_id), "User")
        clean = full_name.strip()
        if not clean:
            raise Problem(422, "Blank full name")
        user["full_name"] = clean
        return user

    @atomic
    def get_user_by_email(self, email):
        return next((u for u in self._users.values() if u["email"] == email), None)

    @atomic
    def get_user_by_id(self, user_id):
        return self._users.get(user_id)

    @atomic
    def get_categories(self):
        return [{"id": i, "name": name} for i, name in self._categories.items()]

    @atomic
    def get_products(self):
        return [p for p in self._products.values() if p["is_active"]]

    @atomic
    def get_product_by_id(self, product_id):
        p = self._products.get(product_id)
        return p if p and p["is_active"] else None

    @atomic
    def import_live_product(
        self,
        name: str,
        category_id: int,
        brand: str,
        image_url: str | None,
        offers: list[dict],
    ) -> dict:
        clean_name = name.strip()
        existing = next(
            (
                p
                for p in self._products.values()
                if p["is_active"] and p["name"].casefold() == clean_name.casefold()
            ),
            None,
        )
        if existing:
            pid = existing["id"]
        else:
            pid = max(self._products, default=0) + 1
            cat_id = category_id if category_id in self._categories else 1
            self._products[pid] = {
                "id": pid,
                "name": clean_name,
                "brand": brand.strip() or clean_name.split()[0],
                "category_id": cat_id,
                "category": self._categories[cat_id],
                "model_code": f"LIVE-{pid}",
                "image_url": image_url,
                "specs": {"source": "Canlı Arama (SerpApi)"},
                "description": f"{clean_name} • Canlı aramadan eklendi",
                "is_active": True,
            }
        stamp = now()
        seen_stores: set[str] = set()
        for idx, offer in enumerate(offers, 1):
            store_name = offer["store"].strip()
            store_key = store_name.casefold()
            if store_key in seen_stores:
                continue
            seen_stores.add(store_key)
            price = Decimal(str(offer["price"])).quantize(Decimal("0.01"))
            prev = next(
                (
                    row
                    for row in self._offers.values()
                    if row["product_id"] == pid
                    and row["store"].casefold() == store_key
                ),
                None,
            )
            if prev:
                prev["current_price"] = price
                prev["url"] = str(offer["url"])
                prev["in_stock"] = True
                prev["is_active"] = True
                lid = prev["listing_id"]
            else:
                lid = max(self._offers, default=100) + 1
                self._offers[lid] = {
                    "listing_id": lid,
                    "product_id": pid,
                    "store_id": 100 + idx,
                    "store": store_name,
                    "current_price": price,
                    "in_stock": True,
                    "is_active": True,
                    "url": str(offer["url"]),
                }
            self._record(lid, price, stamp)
        return self._products[pid]

    @atomic
    def get_product_prices(self, product_id):
        return [r for r in self._offers.values() if r["product_id"] == product_id]

    @atomic
    def get_listing_by_id(self, listing_id):
        return self._offers.get(listing_id)

    def update_listing_price(self, listing_id: int, new_price: Decimal) -> dict:
        return self.simulate(listing_id, new_price)

    @atomic
    def get_price_history(self, product_id, days):
        cutoff = now() - timedelta(days=days)
        return [
            r
            for r in self._history
            if r["product_id"] == product_id and r["recorded_at"] >= cutoff
        ]

    @atomic
    def simulate(self, lid: int, price: Decimal) -> dict:
        row = required(self._offers.get(lid), "Listing")
        stamp = now()
        event = {
            "event_id": uuid4().hex,
            "event": "price_updated",
            "listing_id": lid,
            "product_id": row["product_id"],
            "store_id": row["store_id"],
            "old_price": row["current_price"],
            "new_price": price,
            "timestamp": stamp,
        }
        row["current_price"] = price
        row["in_stock"] = True
        self._record(lid, price, stamp)
        return event

    @atomic
    def create_order(self, user_id: int, items: list[dict]) -> dict:
        lines = []
        for item in items:
            offer = required(self._offers.get(item["listing_id"]), "Listing")
            product = required(self.get_product_by_id(offer["product_id"]), "Product")
            row = normalize([offer])[0]
            if not row["available"]:
                raise Problem(409, "Unavailable listing")
            price = row["current_price"]
            lines.append(
                dict(
                    **item,
                    product_name=product["name"],
                    store=row["store"],
                    unit_price=price,
                    line_total=price * item["quantity"],
                )
            )
        oid = next(self._ids)
        self._orders[oid] = {
            "id": oid,
            "user_id": user_id,
            "items": lines,
            "status": "PENDING",
            "created_at": now(),
            "total_amount": sum(i["line_total"] for i in lines),
        }
        return self._orders[oid]

    @atomic
    def get_user_orders(self, user_id):
        return [o for o in reversed(self._orders.values()) if o["user_id"] == user_id]

    @atomic
    def get_order_by_id(self, order_id):
        return self._orders.get(order_id)

    @atomic
    def update_order_status(self, order_id, status, expected_status):
        row = required(self._orders.get(order_id), "Order")
        if row["status"] != expected_status:
            raise Problem(409, "Order changed concurrently")
        row["status"] = status
        return row

    @atomic
    def create_alert(self, user_id, product_id, target_price):
        product = required(self.get_product_by_id(product_id), "Product")
        if any(
            a["product_id"] == product_id
            and a["target_price"] == target_price
            and not a["is_triggered"]
            for a in self.get_user_alerts(user_id)
        ):
            raise Problem(409, "Duplicate pending alert")
        aid = next(self._ids)
        self._alerts[aid] = {
            "id": aid,
            "user_id": user_id,
            "product_id": product_id,
            "product_name": product["name"],
            "target_price": target_price,
            "is_triggered": False,
        }
        return self._alerts[aid]

    @atomic
    def get_user_alerts(self, user_id):
        return [a for a in self._alerts.values() if a["user_id"] == user_id]

    @atomic
    def delete_alert(self, alert_id, user_id):
        if self._alerts.get(alert_id, {}).get("user_id") != user_id:
            return False
        del self._alerts[alert_id]
        return True

    @atomic
    def claim_matching_alerts(self, product_id):
        if not self.get_product_by_id(product_id):
            return []
        best = cheapest(normalize(self.get_product_prices(product_id)))
        result = []
        if best:
            for a in self._alerts.values():
                if (
                    a["product_id"] == product_id
                    and not a["is_triggered"]
                    and best["current_price"] <= a["target_price"]
                ):
                    a["is_triggered"] = True
                    result.append(dict(a, current_price=best["current_price"]))
        return result
