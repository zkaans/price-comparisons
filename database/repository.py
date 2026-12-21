from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
import pymysql

try:
    from database.connection import get_connection
except ImportError:
    from connection import get_connection


ORDER_STATUSES = {"PENDING", "CONFIRMED", "SHIPPED", "DELIVERED", "CANCELLED"}
UPDATABLE_PRODUCT_FIELDS = {
    "category_id",
    "name",
    "brand",
    "model_code",
    "image_url",
    "description",
    "specs",
}


@contextmanager
def _db_cursor(commit: bool = False):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            yield cur
        if commit:
            conn.commit()
    except (pymysql.err.OperationalError, pymysql.err.InterfaceError):
        try:
            conn.rollback()
        except Exception:
            pass
        raise ConnectionError("Database unavailable") from None
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass
        raise
    finally:
        conn.close()


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _decode_specs(raw) -> dict:
    if raw is None:
        return {}
    if isinstance(raw, dict):
        return dict(raw)
    if isinstance(raw, (bytes, bytearray)):
        raw = raw.decode("utf-8")
    return json.loads(raw)


def _format_user(row: dict) -> dict:
    return {
        "id": int(row["id"]),
        "email": row["email"],
        "role": row["role"],
        "password_hash": row["password_hash"],
        "full_name": row.get("full_name"),
    }


def _format_product(row: dict) -> dict:
    return {
        "id": int(row["id"]),
        "name": row["name"],
        "category_id": int(row["category_id"]),
        "category": row["category"],
        "brand": row["brand"] or "",
        "model_code": row["model_code"] or "",
        "image_url": row["image_url"],
        "is_active": bool(row["is_active"]),
        "specs": _decode_specs(row["specs"]),
        "description": row["description"] or "",
    }


def _format_listing(row: dict) -> dict:
    return {
        "listing_id": int(row["id"]),
        "product_id": int(row["product_id"]) if row["product_id"] is not None else None,
        "store_id": int(row["store_id"]),
        "store": row["store"],
        "current_price": Decimal(str(row["current_price"])),
        "url": row["url"],
        "in_stock": bool(row["in_stock"]),
        "is_active": bool(row["is_active"]),
    }


def _format_alert(row: dict) -> dict:
    return {
        "id": int(row["id"]),
        "user_id": int(row["user_id"]),
        "product_id": int(row["product_id"]),
        "product_name": row["product_name"],
        "target_price": Decimal(str(row["target_price"])),
        "is_triggered": bool(row["is_triggered"]),
    }


def _load_order(cur, order_id: int) -> dict | None:
    cur.execute(
        "SELECT id, user_id, total_amount, status, created_at FROM orders WHERE id = %s",
        (order_id,),
    )
    order = cur.fetchone()
    if not order:
        return None

    cur.execute(
        """
        SELECT oi.listing_id, oi.quantity, oi.unit_price,
               COALESCE(p.name, '') AS product_name, s.name AS store
        FROM order_items oi
        JOIN product_listings pl ON pl.id = oi.listing_id
        LEFT JOIN products p ON p.id = pl.product_id
        JOIN stores s ON s.id = pl.store_id
        WHERE oi.order_id = %s
        ORDER BY oi.id ASC
        """,
        (order_id,),
    )
    items = []
    for line in cur.fetchall():
        unit_price = Decimal(str(line["unit_price"]))
        qty = int(line["quantity"])
        items.append(
            {
                "listing_id": int(line["listing_id"]),
                "product_name": line["product_name"],
                "store": line["store"],
                "quantity": qty,
                "unit_price": unit_price,
                "line_total": unit_price * qty,
            }
        )

    return {
        "id": int(order["id"]),
        "user_id": int(order["user_id"]),
        "created_at": _as_utc(order["created_at"]),
        "status": order["status"],
        "total_amount": Decimal(str(order["total_amount"])),
        "items": items,
    }


# --- USERS (Backend Contract) ---

def create_user(email: str, password_hash: str) -> dict:
    normalized = email.strip().lower()
    with _db_cursor(commit=True) as cur:
        try:
            cur.execute(
                "INSERT INTO users (email, password_hash, role) VALUES (%s, %s, 'user')",
                (normalized, password_hash),
            )
        except pymysql.err.IntegrityError:
            raise ValueError("Email already exists") from None
        return {
            "id": int(cur.lastrowid),
            "email": normalized,
            "role": "user",
            "password_hash": password_hash,
            "full_name": None,
        }


def get_user_by_email(email: str) -> dict | None:
    with _db_cursor() as cur:
        cur.execute(
            "SELECT id, email, role, password_hash, full_name FROM users WHERE email = %s",
            (email.strip().lower(),),
        )
        row = cur.fetchone()
        return _format_user(row) if row else None


def get_user_by_id(user_id: int) -> dict | None:
    with _db_cursor() as cur:
        cur.execute(
            "SELECT id, email, role, password_hash, full_name FROM users WHERE id = %s",
            (user_id,),
        )
        row = cur.fetchone()
        return _format_user(row) if row else None


def update_user_profile(user_id: int, full_name: str) -> dict:
    clean = full_name.strip()
    if not clean:
        raise ValueError("Full name cannot be blank")
    with _db_cursor(commit=True) as cur:
        cur.execute(
            "UPDATE users SET full_name = %s WHERE id = %s",
            (clean, user_id),
        )
        cur.execute(
            "SELECT id, email, role, password_hash, full_name FROM users WHERE id = %s",
            (user_id,),
        )
        row = cur.fetchone()
        if not row:
            raise KeyError(f"User not found: {user_id}")
        return _format_user(row)


# --- CATALOG & PRICES (Backend Contract) ---

def get_categories() -> list[dict]:
    with _db_cursor() as cur:
        cur.execute("SELECT id, name FROM categories ORDER BY id ASC")
        return [{"id": int(r["id"]), "name": r["name"]} for r in cur.fetchall()]


def get_products() -> list[dict]:
    with _db_cursor() as cur:
        cur.execute(
            """
            SELECT p.id, p.name, p.category_id, c.name AS category,
                   p.brand, p.model_code, p.image_url, p.is_active,
                   p.specs, p.description
            FROM products p
            JOIN categories c ON c.id = p.category_id
            WHERE p.is_active = TRUE
            ORDER BY p.id ASC
            """
        )
        return [_format_product(r) for r in cur.fetchall()]


def get_product_by_id(product_id: int) -> dict | None:
    with _db_cursor() as cur:
        cur.execute(
            """
            SELECT p.id, p.name, p.category_id, c.name AS category,
                   p.brand, p.model_code, p.image_url, p.is_active,
                   p.specs, p.description
            FROM products p
            JOIN categories c ON c.id = p.category_id
            WHERE p.id = %s AND p.is_active = TRUE
            """,
            (product_id,),
        )
        row = cur.fetchone()
        return _format_product(row) if row else None


def get_product_prices(product_id: int) -> list[dict]:
    with _db_cursor() as cur:
        cur.execute(
            """
            SELECT pl.id, pl.product_id, pl.store_id, s.name AS store,
                   pl.current_price, pl.url, pl.in_stock, pl.is_active
            FROM product_listings pl
            JOIN stores s ON s.id = pl.store_id
            WHERE pl.product_id = %s
            ORDER BY pl.id ASC
            """,
            (product_id,),
        )
        return [_format_listing(r) for r in cur.fetchall()]


def get_listing_by_id(listing_id: int) -> dict | None:
    with _db_cursor() as cur:
        cur.execute(
            """
            SELECT pl.id, pl.product_id, pl.store_id, s.name AS store,
                   pl.current_price, pl.url, pl.in_stock,
                   (pl.is_active AND COALESCE(p.is_active, FALSE)) AS is_active
            FROM product_listings pl
            JOIN stores s ON s.id = pl.store_id
            LEFT JOIN products p ON p.id = pl.product_id
            WHERE pl.id = %s
            """,
            (listing_id,),
        )
        row = cur.fetchone()
        return _format_listing(row) if row else None


def get_price_history(product_id: int, days: int) -> list[dict]:
    now_utc = datetime.now(timezone.utc)
    cutoff = (now_utc - timedelta(days=days)).replace(tzinfo=None)
    upper = now_utc.replace(tzinfo=None)
    with _db_cursor() as cur:
        cur.execute(
            """
            SELECT ph.listing_id, s.name AS store, ph.recorded_at, ph.price
            FROM price_history ph
            JOIN product_listings pl ON pl.id = ph.listing_id
            JOIN stores s ON s.id = pl.store_id
            WHERE pl.product_id = %s
              AND ph.recorded_at >= %s
              AND ph.recorded_at <= %s
            ORDER BY ph.recorded_at ASC
            """,
            (product_id, cutoff, upper),
        )
        return [
            {
                "listing_id": int(r["listing_id"]),
                "store": r["store"],
                "recorded_at": _as_utc(r["recorded_at"]),
                "price": Decimal(str(r["price"])),
            }
            for r in cur.fetchall()
        ]


# --- ORDERS (Backend Contract) ---

def create_order(user_id: int, items: list[dict]) -> dict:
    if not items:
        raise ValueError("Order requires at least one item")

    ordered_ids = sorted({int(i["listing_id"]) for i in items})
    with _db_cursor(commit=True) as cur:
        placeholders = ", ".join(["%s"] * len(ordered_ids))
        # Deterministic lock order prevents deadlocks across concurrent checkouts
        cur.execute(
            f"""
            SELECT pl.id, pl.product_id, pl.current_price, pl.in_stock, pl.is_active,
                   p.is_active AS product_active
            FROM product_listings pl
            LEFT JOIN products p ON p.id = pl.product_id
            WHERE pl.id IN ({placeholders})
            ORDER BY pl.id ASC
            FOR UPDATE
            """,
            ordered_ids,
        )
        locked = {int(r["id"]): r for r in cur.fetchall()}

        resolved = []
        total = Decimal("0.00")
        for item in items:
            lid = int(item["listing_id"])
            qty = int(item["quantity"])
            if qty <= 0:
                raise ValueError("Quantity must be positive")
            row = locked.get(lid)
            if not row or not row["product_id"] or not row["product_active"]:
                raise KeyError(f"Listing not found: {lid}")
            price = Decimal(str(row["current_price"]))
            if not row["is_active"] or not row["in_stock"] or price <= 0:
                raise ValueError(f"Unavailable listing: {lid}")
            total += price * qty
            resolved.append((lid, qty, price))

        try:
            cur.execute(
                "INSERT INTO orders (user_id, total_amount, status) VALUES (%s, %s, 'PENDING')",
                (user_id, total),
            )
        except pymysql.err.IntegrityError:
            raise KeyError(f"User not found: {user_id}") from None

        order_id = int(cur.lastrowid)
        for lid, qty, unit_price in resolved:
            cur.execute(
                """
                INSERT INTO order_items (order_id, listing_id, quantity, unit_price)
                VALUES (%s, %s, %s, %s)
                """,
                (order_id, lid, qty, unit_price),
            )

        return _load_order(cur, order_id)


def get_user_orders(user_id: int) -> list[dict]:
    with _db_cursor() as cur:
        cur.execute(
            "SELECT id FROM orders WHERE user_id = %s ORDER BY created_at DESC, id DESC",
            (user_id,),
        )
        order_ids = [int(r["id"]) for r in cur.fetchall()]
        return [_load_order(cur, oid) for oid in order_ids]


def get_order_by_id(order_id: int) -> dict | None:
    with _db_cursor() as cur:
        return _load_order(cur, order_id)


def update_order_status(order_id: int, status: str, expected_status: str) -> dict:
    if status not in ORDER_STATUSES:
        raise ValueError(f"Invalid status: {status}")

    with _db_cursor(commit=True) as cur:
        cur.execute("SELECT status FROM orders WHERE id = %s FOR UPDATE", (order_id,))
        row = cur.fetchone()
        if not row:
            raise KeyError(f"Order not found: {order_id}")
        if row["status"] != expected_status:
            raise ValueError("Order changed concurrently")

        cur.execute(
            "UPDATE orders SET status = %s WHERE id = %s AND status = %s",
            (status, order_id, expected_status),
        )
        if cur.rowcount == 0:
            raise ValueError("Order changed concurrently")
        return _load_order(cur, order_id)


# --- PRICE ALERTS (Backend Contract) ---

def create_alert(user_id: int, product_id: int, target_price: Decimal) -> dict:
    price = Decimal(str(target_price)).quantize(Decimal("0.01"))
    if price <= 0:
        raise ValueError("Target price must be positive")

    with _db_cursor(commit=True) as cur:
        cur.execute(
            "SELECT id, name FROM products WHERE id = %s AND is_active = TRUE",
            (product_id,),
        )
        product = cur.fetchone()
        if not product:
            raise KeyError(f"Product not found: {product_id}")

        try:
            cur.execute(
                """
                INSERT INTO price_alerts (user_id, product_id, target_price, is_triggered)
                VALUES (%s, %s, %s, FALSE)
                """,
                (user_id, product_id, price),
            )
        except pymysql.err.IntegrityError as exc:
            # 1062 = duplicate pending alert, 1452 = missing user FK
            if exc.args and exc.args[0] == 1062:
                raise ValueError("Duplicate pending alert") from None
            raise KeyError("Referenced user or product not found") from None

        return {
            "id": int(cur.lastrowid),
            "user_id": int(user_id),
            "product_id": int(product_id),
            "product_name": product["name"],
            "target_price": price,
            "is_triggered": False,
        }


def get_user_alerts(user_id: int) -> list[dict]:
    with _db_cursor() as cur:
        cur.execute(
            """
            SELECT pa.id, pa.user_id, pa.product_id, p.name AS product_name,
                   pa.target_price, pa.is_triggered
            FROM price_alerts pa
            JOIN products p ON p.id = pa.product_id
            WHERE pa.user_id = %s
            ORDER BY pa.id ASC
            """,
            (user_id,),
        )
        return [_format_alert(r) for r in cur.fetchall()]


def delete_alert(alert_id: int, user_id: int) -> bool:
    with _db_cursor(commit=True) as cur:
        cur.execute(
            "DELETE FROM price_alerts WHERE id = %s AND user_id = %s",
            (alert_id, user_id),
        )
        return cur.rowcount > 0


def claim_matching_alerts(product_id: int) -> list[dict]:
    with _db_cursor(commit=True) as cur:
        cur.execute(
            "SELECT id, name FROM products WHERE id = %s AND is_active = TRUE FOR UPDATE",
            (product_id,),
        )
        product = cur.fetchone()
        if not product:
            return []

        cur.execute(
            """
            SELECT MIN(current_price) AS best_price
            FROM product_listings
            WHERE product_id = %s AND is_active = TRUE AND in_stock = TRUE AND current_price > 0
            """,
            (product_id,),
        )
        best_row = cur.fetchone()
        if not best_row or best_row["best_price"] is None:
            return []

        best_price = Decimal(str(best_row["best_price"]))
        cur.execute(
            """
            SELECT id, user_id, product_id, target_price
            FROM price_alerts
            WHERE product_id = %s AND is_triggered = FALSE AND target_price >= %s
            ORDER BY id ASC
            FOR UPDATE
            """,
            (product_id, best_price),
        )
        matched = cur.fetchall()
        if not matched:
            return []

        ids = [int(r["id"]) for r in matched]
        placeholders = ", ".join(["%s"] * len(ids))
        cur.execute(
            f"UPDATE price_alerts SET is_triggered = TRUE WHERE id IN ({placeholders}) AND is_triggered = FALSE",
            ids,
        )

        return [
            {
                "id": int(r["id"]),
                "user_id": int(r["user_id"]),
                "product_id": int(r["product_id"]),
                "product_name": product["name"],
                "target_price": Decimal(str(r["target_price"])),
                "is_triggered": True,
                "current_price": best_price,
            }
            for r in matched
        ]


# --- PRODUCT ADMIN CRUD & SCRAPER WRITE (Members 3 & 4) ---

def create_product(category_id: int, name: str, brand: str | None = None,
                   model_code: str | None = None, image_url: str | None = None,
                   description: str | None = None, specs: dict | None = None) -> int:
    with _db_cursor(commit=True) as cur:
        cur.execute(
            """
            INSERT INTO products (category_id, name, brand, model_code, image_url, description, specs)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                category_id,
                name,
                brand,
                model_code,
                image_url,
                description,
                json.dumps(specs, ensure_ascii=False) if specs is not None else None,
            ),
        )
        return int(cur.lastrowid)


def update_product(product_id: int, fields: dict) -> bool:
    clean = {k: v for k, v in fields.items() if k in UPDATABLE_PRODUCT_FIELDS}
    if not clean:
        return False
    if "specs" in clean and isinstance(clean["specs"], dict):
        clean["specs"] = json.dumps(clean["specs"], ensure_ascii=False)

    set_clause = ", ".join(f"{col} = %s" for col in clean)
    params = list(clean.values()) + [product_id]
    with _db_cursor(commit=True) as cur:
        cur.execute(
            f"UPDATE products SET {set_clause} WHERE id = %s AND is_active = TRUE",
            params,
        )
        return cur.rowcount > 0


def soft_delete_product(product_id: int) -> bool:
    with _db_cursor(commit=True) as cur:
        cur.execute("UPDATE products SET is_active = FALSE WHERE id = %s", (product_id,))
        return cur.rowcount > 0


def upsert_listing(store_id: int, external_id: str, url: str,
                   current_price: float | Decimal, in_stock: bool = True,
                   product_id: int | None = None) -> dict:
    """Scraper giriş noktası: ilanı ve fiyat geçmişini kaydeder; alarm tetiklemeyi backend worker'a bırakır."""
    price = Decimal(str(current_price)).quantize(Decimal("0.01"))
    if price <= 0:
        raise ValueError("Price must be positive")

    with _db_cursor(commit=True) as cur:
        if product_id is not None:
            # Lock product row to coordinate with concurrent claim_matching_alerts
            cur.execute("SELECT id FROM products WHERE id = %s FOR UPDATE", (product_id,))

        cur.execute(
            "SELECT id, product_id, current_price FROM product_listings WHERE store_id = %s AND external_id = %s FOR UPDATE",
            (store_id, external_id),
        )
        existing = cur.fetchone()
        old_price = Decimal(str(existing["current_price"])) if existing else None

        if existing is None:
            cur.execute(
                """
                INSERT INTO product_listings (product_id, store_id, external_id, url, current_price, in_stock, is_active)
                VALUES (%s, %s, %s, %s, %s, %s, TRUE)
                """,
                (product_id, store_id, external_id, url, price, in_stock),
            )
            listing_id = int(cur.lastrowid)
            cur.execute(
                "INSERT INTO price_history (listing_id, price) VALUES (%s, %s)",
                (listing_id, price),
            )
            linked_product_id = product_id
        else:
            listing_id = int(existing["id"])
            linked_product_id = product_id if product_id is not None else existing["product_id"]
            cur.execute(
                """
                UPDATE product_listings
                SET product_id = %s, url = %s, current_price = %s, in_stock = %s
                WHERE id = %s
                """,
                (linked_product_id, url, price, in_stock, listing_id),
            )
            if old_price != price:
                cur.execute(
                    "INSERT INTO price_history (listing_id, price) VALUES (%s, %s)",
                    (listing_id, price),
                )

        if linked_product_id is not None:
            cur.execute(
                """
                UPDATE products
                SET min_price = (
                  SELECT MIN(current_price) FROM product_listings
                  WHERE product_id = %s AND is_active = TRUE AND in_stock = TRUE
                )
                WHERE id = %s
                """,
                (linked_product_id, linked_product_id),
            )

        return {
            "listing_id": listing_id,
            "product_id": int(linked_product_id) if linked_product_id is not None else None,
            "store_id": int(store_id),
            "old_price": old_price,
            "new_price": price,
        }


def update_listing_price(listing_id: int, new_price: float | Decimal) -> dict:
    """Admin/demo fiyat güncellemesi: listings + price_history + min_price günceller ve Event dict döner."""
    from datetime import UTC, datetime
    from uuid import uuid4

    price = Decimal(str(new_price)).quantize(Decimal("0.01"))
    if price <= 0:
        raise ValueError("Price must be positive")

    with _db_cursor(commit=True) as cur:
        cur.execute(
            "SELECT id, product_id, store_id, current_price FROM product_listings WHERE id = %s FOR UPDATE",
            (listing_id,),
        )
        row = cur.fetchone()
        if not row:
            raise KeyError("Listing not found")

        old_price = Decimal(str(row["current_price"]))
        cur.execute(
            "UPDATE product_listings SET current_price = %s, in_stock = TRUE WHERE id = %s",
            (price, listing_id),
        )
        if old_price != price:
            cur.execute(
                "INSERT INTO price_history (listing_id, price) VALUES (%s, %s)",
                (listing_id, price),
            )
        if row["product_id"] is not None:
            cur.execute(
                """
                UPDATE products
                SET min_price = (
                  SELECT MIN(current_price) FROM product_listings
                  WHERE product_id = %s AND is_active = TRUE AND in_stock = TRUE
                )
                WHERE id = %s
                """,
                (row["product_id"], row["product_id"]),
            )
        return {
            "event_id": uuid4().hex,
            "event": "price_updated",
            "product_id": int(row["product_id"]),
            "listing_id": int(row["id"]),
            "store_id": int(row["store_id"]),
            "old_price": old_price,
            "new_price": price,
            "timestamp": datetime.now(UTC).isoformat(),
        }


def get_or_create_store(name: str, base_url: str = "https://example.com") -> int:
    clean_name = name.strip() or "Unknown"
    with _db_cursor(commit=True) as cur:
        cur.execute("SELECT id FROM stores WHERE name = %s", (clean_name,))
        row = cur.fetchone()
        if row:
            return int(row["id"])
        cur.execute(
            "INSERT INTO stores (name, base_url) VALUES (%s, %s)",
            (clean_name, base_url),
        )
        return int(cur.lastrowid)


def import_live_product(
    name: str,
    category_id: int,
    brand: str,
    image_url: str | None,
    offers: list[dict],
) -> dict:
    from hashlib import sha256

    clean_name = name.strip()
    if not clean_name or not offers:
        raise ValueError("Product name and offers are required")

    with _db_cursor(commit=True) as cur:
        cur.execute(
            "SELECT id FROM products WHERE LOWER(name) = LOWER(%s) AND is_active = TRUE LIMIT 1",
            (clean_name,),
        )
        existing = cur.fetchone()
        if existing:
            product_id = int(existing["id"])
        else:
            cur.execute("SELECT id FROM categories WHERE id = %s", (category_id,))
            cat_row = cur.fetchone()
            if not cat_row:
                cur.execute("SELECT id FROM categories ORDER BY id ASC LIMIT 1")
                cat_row = cur.fetchone()
            resolved_cat = int(cat_row["id"]) if cat_row else category_id
            cur.execute(
                """
                INSERT INTO products (category_id, name, brand, image_url, description)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    resolved_cat,
                    clean_name,
                    brand.strip() or None,
                    image_url,
                    f"{clean_name} • Canlı aramadan eklendi",
                ),
            )
            product_id = int(cur.lastrowid)

    seen_stores: set[int] = set()
    for offer in offers:
        store_id = get_or_create_store(offer["store"])
        if store_id in seen_stores:
            continue
        seen_stores.add(store_id)
        ext_id = sha256(f"{product_id}|{store_id}".encode("utf-8")).hexdigest()
        upsert_listing(
            store_id=store_id,
            external_id=ext_id,
            url=str(offer["url"])[:1000],
            current_price=Decimal(str(offer["price"])),
            in_stock=True,
            product_id=product_id,
        )

    product = get_product_by_id(product_id)
    if not product:
        raise KeyError(f"Product not found: {product_id}")
    return product
