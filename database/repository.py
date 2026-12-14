from decimal import Decimal
import json

try:
    from database.connection import get_connection
except ImportError:
    from connection import get_connection


SORT_OPTIONS = {
    "price_asc": "p.min_price IS NULL, p.min_price ASC",
    "price_desc": "p.min_price IS NULL, p.min_price DESC",
    "newest": "p.created_at DESC",
}

ORDER_STATUSES = {"pending", "preparing", "shipped", "delivered", "cancelled"}
UPDATABLE_PRODUCT_FIELDS = {"category_id", "name", "brand", "model_code", "image_url", "description", "specs"}


# --- ÜRÜN SORGULARI ---

def search_products(query: str | None = None, category_id: int | None = None, sort_by: str = "price_asc"):
    order_clause = SORT_OPTIONS.get(sort_by, SORT_OPTIONS["price_asc"])
    sql = """
        SELECT p.id, p.name, p.brand, p.image_url, p.min_price, c.name AS category_name
        FROM products p
        JOIN categories c ON c.id = p.category_id
        WHERE p.is_active = TRUE
    """
    params = []

    if category_id is not None:
        sql += " AND p.category_id = %s"
        params.append(category_id)

    if query and query.strip():
        q = query.strip()
        # FULLTEXT kısa kelimelerde (<3 harf) boş dönebilir; LIKE yedek olarak eklenir
        sql += " AND (MATCH(p.name) AGAINST(%s IN NATURAL LANGUAGE MODE) OR p.name LIKE %s)"
        params.extend([q, f"%{q}%"])

    sql += f" ORDER BY {order_clause} LIMIT 50"

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()
    finally:
        conn.close()


def get_product_detail(product_id: int):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT p.*, c.name AS category_name
                FROM products p
                JOIN categories c ON c.id = p.category_id
                WHERE p.id = %s AND p.is_active = TRUE
                """,
                (product_id,),
            )
            product = cur.fetchone()
            if not product:
                return None

            cur.execute(
                """
                SELECT pl.id, pl.store_id, s.name AS store_name, pl.url,
                       pl.current_price, pl.in_stock, pl.last_checked_at
                FROM product_listings pl
                JOIN stores s ON s.id = pl.store_id
                WHERE pl.product_id = %s
                ORDER BY pl.in_stock DESC, pl.current_price ASC
                """,
                (product_id,),
            )
            listings = cur.fetchall()

            cur.execute(
                """
                SELECT ph.listing_id, s.name AS store_name, ph.price, ph.recorded_at
                FROM price_history ph
                JOIN product_listings pl ON pl.id = ph.listing_id
                JOIN stores s ON s.id = pl.store_id
                WHERE pl.product_id = %s
                ORDER BY ph.recorded_at ASC
                """,
                (product_id,),
            )
            history = cur.fetchall()

            product["listings"] = listings
            product["price_history"] = history
            return product
    finally:
        conn.close()


def create_product(category_id: int, name: str, brand: str | None = None,
                   model_code: str | None = None, image_url: str | None = None,
                   description: str | None = None, specs: dict | None = None) -> int:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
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
            product_id = cur.lastrowid
        conn.commit()
        return product_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def update_product(product_id: int, fields: dict) -> bool:
    clean = {k: v for k, v in fields.items() if k in UPDATABLE_PRODUCT_FIELDS}
    if not clean:
        return False
    if "specs" in clean and isinstance(clean["specs"], dict):
        clean["specs"] = json.dumps(clean["specs"], ensure_ascii=False)

    set_clause = ", ".join(f"{col} = %s" for col in clean)
    params = list(clean.values()) + [product_id]

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(f"UPDATE products SET {set_clause} WHERE id = %s AND is_active = TRUE", params)
            updated = cur.rowcount > 0
        conn.commit()
        return updated
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def soft_delete_product(product_id: int) -> bool:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("UPDATE products SET is_active = FALSE WHERE id = %s", (product_id,))
            deleted = cur.rowcount > 0
        conn.commit()
        return deleted
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# --- KULLANICI SORGULARI ---

def create_user(full_name: str, email: str, password_hash: str, role: str = "user") -> int:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO users (full_name, email, password_hash, role) VALUES (%s, %s, %s, %s)",
                (full_name, email.strip().lower(), password_hash, role),
            )
            user_id = cur.lastrowid
        conn.commit()
        return user_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_user_by_email(email: str):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM users WHERE email = %s", (email.strip().lower(),))
            return cur.fetchone()
    finally:
        conn.close()


# --- SİPARİŞ SORGULARI ---

def create_order(user_id: int, items: list[dict]) -> int:
    """items örneği: [{"listing_id": 1, "quantity": 2}]"""
    if not items:
        raise ValueError("Sipariş en az 1 ürün içermeli.")

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            resolved = []
            total = Decimal("0.00")

            for item in items:
                qty = int(item["quantity"])
                if qty <= 0:
                    raise ValueError("Adet 0'dan büyük olmalı.")

                cur.execute(
                    "SELECT id, current_price, in_stock FROM product_listings WHERE id = %s",
                    (item["listing_id"],),
                )
                listing = cur.fetchone()
                if not listing or not listing["in_stock"]:
                    raise ValueError(f"İlan bulunamadı veya stokta yok: {item['listing_id']}")

                unit_price = Decimal(str(listing["current_price"]))
                total += unit_price * qty
                resolved.append((listing["id"], qty, unit_price))

            cur.execute(
                "INSERT INTO orders (user_id, total_amount, status) VALUES (%s, %s, 'pending')",
                (user_id, total),
            )
            order_id = cur.lastrowid

            for listing_id, qty, unit_price in resolved:
                cur.execute(
                    """
                    INSERT INTO order_items (order_id, listing_id, quantity, unit_price)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (order_id, listing_id, qty, unit_price),
                )
        conn.commit()
        return order_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def update_order_status(order_id: int, status: str) -> bool:
    if status not in ORDER_STATUSES:
        raise ValueError(f"Geçersiz sipariş durumu: {status}")

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("UPDATE orders SET status = %s WHERE id = %s", (status, order_id))
            updated = cur.rowcount > 0
        conn.commit()
        return updated
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_user_orders(user_id: int):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT o.id, o.total_amount, o.status, o.created_at,
                       oi.quantity, oi.unit_price, p.name AS product_name, s.name AS store_name
                FROM orders o
                JOIN order_items oi ON oi.order_id = o.id
                JOIN product_listings pl ON pl.id = oi.listing_id
                LEFT JOIN products p ON p.id = pl.product_id
                JOIN stores s ON s.id = pl.store_id
                WHERE o.user_id = %s
                ORDER BY o.created_at DESC
                """,
                (user_id,),
            )
            return cur.fetchall()
    finally:
        conn.close()


# --- FİYAT ALARMI SORGULARI ---

def create_price_alert(user_id: int, product_id: int, target_price: float) -> int:
    price = Decimal(str(target_price))
    if price <= 0:
        raise ValueError("Hedef fiyat 0'dan büyük olmalı.")

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO price_alerts (user_id, product_id, target_price, is_triggered)
                VALUES (%s, %s, %s, FALSE)
                ON DUPLICATE KEY UPDATE target_price = VALUES(target_price), is_triggered = FALSE
                """,
                (user_id, product_id, price),
            )
            alert_id = cur.lastrowid
        conn.commit()
        return alert_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_user_alerts(user_id: int):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT pa.id, pa.product_id, p.name AS product_name,
                       p.min_price, pa.target_price, pa.is_triggered, pa.created_at
                FROM price_alerts pa
                JOIN products p ON p.id = pa.product_id
                WHERE pa.user_id = %s
                ORDER BY pa.created_at DESC
                """,
                (user_id,),
            )
            return cur.fetchall()
    finally:
        conn.close()


# --- SCRAPER (4. KİŞİ) İÇİN TEK GİRİŞ NOKTASI ---

def upsert_listing(store_id: int, external_id: str, url: str,
                   current_price: float, in_stock: bool = True,
                   product_id: int | None = None) -> int:
    """İlanı ekler/günceller, fiyat değiştiyse geçmişe yazar, min_price ve alarmları günceller."""
    price = Decimal(str(current_price)).quantize(Decimal("0.01"))
    if price <= 0:
        raise ValueError("Fiyat 0'dan büyük olmalı.")

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, product_id, current_price FROM product_listings WHERE store_id = %s AND external_id = %s",
                (store_id, external_id),
            )
            existing = cur.fetchone()

            if existing is None:
                cur.execute(
                    """
                    INSERT INTO product_listings (product_id, store_id, external_id, url, current_price, in_stock)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (product_id, store_id, external_id, url, price, in_stock),
                )
                listing_id = cur.lastrowid
                cur.execute(
                    "INSERT INTO price_history (listing_id, price) VALUES (%s, %s)",
                    (listing_id, price),
                )
                linked_product_id = product_id
            else:
                listing_id = existing["id"]
                linked_product_id = product_id if product_id is not None else existing["product_id"]
                cur.execute(
                    """
                    UPDATE product_listings
                    SET product_id = %s, url = %s, current_price = %s, in_stock = %s
                    WHERE id = %s
                    """,
                    (linked_product_id, url, price, in_stock, listing_id),
                )
                if Decimal(str(existing["current_price"])) != price:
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
                      WHERE product_id = %s AND in_stock = TRUE
                    )
                    WHERE id = %s
                    """,
                    (linked_product_id, linked_product_id),
                )
                if in_stock:
                    cur.execute(
                        """
                        UPDATE price_alerts
                        SET is_triggered = TRUE
                        WHERE product_id = %s AND is_triggered = FALSE AND target_price >= %s
                        """,
                        (linked_product_id, price),
                    )

        conn.commit()
        return listing_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
