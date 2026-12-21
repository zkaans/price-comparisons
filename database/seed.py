from datetime import datetime, timedelta, timezone
import json
import random
import sys
from pwdlib import PasswordHash

try:
    from database.connection import get_connection
except ImportError:
    from connection import get_connection

hasher = PasswordHash.recommended()


def seed_base(cur):
    """Zorunlu başlangıç verisi: kategoriler, mağazalar, admin."""
    categories = ["Elektronik", "Telefon", "Bilgisayar", "Ev & Yaşam", "Moda", "Oyun"]
    for name in categories:
        cur.execute("INSERT IGNORE INTO categories (name) VALUES (%s)", (name,))

    stores = [
        ("Teknosa", "https://www.teknosa.com"),
        ("MediaMarkt", "https://www.mediamarkt.com.tr"),
        ("Amazon", "https://www.amazon.com.tr"),
        ("Hepsiburada", "https://www.hepsiburada.com"),
        ("Vatan", "https://www.vatanbilgisayar.com"),
    ]
    for name, url in stores:
        cur.execute(
            "INSERT IGNORE INTO stores (name, base_url) VALUES (%s, %s)",
            (name, url),
        )

    cur.execute(
        """
        INSERT IGNORE INTO users (full_name, email, password_hash, role)
        VALUES (%s, %s, %s, 'admin')
        """,
        ("Sistem Yöneticisi", "admin@example.com", hasher.hash("AdminPass123!")),
    )


def seed_mock(cur):
    """Test verisi: örnek ürünler, mağaza fiyatları, 30 günlük geçmiş ve örnek kullanıcı/alarm."""
    cur.execute("SELECT id, name FROM categories")
    cat_map = {row["name"]: row["id"] for row in cur.fetchall()}

    cur.execute("SELECT id, name, base_url FROM stores")
    stores = cur.fetchall()

    sample_products = [
        ("Telefon", "iPhone 17", "Apple", "DEMO-1", 64999, {"ram": "8GB", "storage": "128GB", "warranty_months": 24}),
        ("Telefon", "Samsung Galaxy S25", "Samsung", "DEMO-2", 52999, {"ram": "8GB", "storage": "256GB", "warranty_months": 24}),
        ("Bilgisayar", "MacBook Air M4", "Apple", "DEMO-3", 49999, {"ram": "16GB", "ssd": "256GB", "warranty_months": 24}),
        ("Oyun", "PlayStation 5", "Sony", "DEMO-4", 27999, {"storage": "1TB", "edition": "Digital", "warranty_months": 24}),
        ("Elektronik", "Samsung Galaxy Tab S10", "Samsung", "DEMO-5", 31999, {"storage": "256GB", "warranty_months": 24}),
        ("Bilgisayar", "MacBook Pro M4", "Apple", "DEMO-6", 89999, {"ram": "16GB", "ssd": "512GB", "warranty_months": 24}),
    ]

    random.seed(42)
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    for idx, (cat_name, name, brand, code, base_price, specs) in enumerate(sample_products, start=1):
        cur.execute(
            """
            INSERT IGNORE INTO products (category_id, name, brand, model_code, description, specs)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                cat_map[cat_name],
                name,
                brand,
                code,
                f"{name} - Örnek ürün",
                json.dumps(specs, ensure_ascii=False),
            ),
        )
        cur.execute("SELECT id FROM products WHERE model_code = %s", (code,))
        product_id = cur.fetchone()["id"]

        for store in stores[:4]:
            external_id = f"{store['name'].lower()}-{idx}"
            price = round(base_price * random.uniform(0.92, 1.08), 2)
            url = f"{store['base_url']}/urun/{external_id}"

            cur.execute(
                """
                INSERT IGNORE INTO product_listings
                  (product_id, store_id, external_id, url, current_price, in_stock, is_active)
                VALUES (%s, %s, %s, %s, %s, TRUE, TRUE)
                """,
                (product_id, store["id"], external_id, url, price),
            )
            cur.execute(
                "SELECT id FROM product_listings WHERE store_id = %s AND external_id = %s",
                (store["id"], external_id),
            )
            listing_id = cur.fetchone()["id"]

            cur.execute("SELECT COUNT(*) AS c FROM price_history WHERE listing_id = %s", (listing_id,))
            if cur.fetchone()["c"] == 0:
                hist_price = base_price
                for day in range(30, 0, -1):
                    hist_price = round(max(1.0, hist_price * random.uniform(0.97, 1.03)), 2)
                    recorded_at = now - timedelta(days=day)
                    cur.execute(
                        "INSERT INTO price_history (listing_id, price, recorded_at) VALUES (%s, %s, %s)",
                        (listing_id, hist_price, recorded_at),
                    )
                cur.execute(
                    "INSERT INTO price_history (listing_id, price, recorded_at) VALUES (%s, %s, %s)",
                    (listing_id, price, now),
                )

        cur.execute(
            """
            UPDATE products
            SET min_price = (
              SELECT MIN(current_price) FROM product_listings
              WHERE product_id = %s AND is_active = TRUE AND in_stock = TRUE
            )
            WHERE id = %s
            """,
            (product_id, product_id),
        )

    cur.execute(
        """
        INSERT IGNORE INTO users (full_name, email, password_hash, role)
        VALUES (%s, %s, %s, 'user')
        """,
        ("Demo Kullanıcı", "demo@example.com", hasher.hash("DemoPass123!")),
    )
    cur.execute("SELECT id FROM users WHERE email = 'demo@example.com'")
    user_id = cur.fetchone()["id"]

    cur.execute("SELECT id, min_price FROM products LIMIT 1")
    first_product = cur.fetchone()
    if first_product and first_product["min_price"]:
        target = round(float(first_product["min_price"]) * 0.90, 2)
        cur.execute(
            """
            INSERT IGNORE INTO price_alerts (user_id, product_id, target_price)
            VALUES (%s, %s, %s)
            """,
            (user_id, first_product["id"], target),
        )


def main():
    include_mock = "--mock" in sys.argv
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            seed_base(cur)
            if include_mock:
                seed_mock(cur)
        conn.commit()
        mode = "base + mock" if include_mock else "sadece base"
        print(f"Seed tamamlandı ({mode}).")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()
