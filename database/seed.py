import datetime
import hashlib
import json
import random
import sys

try:
    from database.connection import get_connection
except ImportError:
    from connection import get_connection


def hash_password(password: str) -> str:
    # shortcut: pbkdf2 for seed; switch to backend's bcrypt/argon2 helper when auth is ready
    salt = b"pricewise-dev-salt"
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 100_000).hex()


def seed_base(cur):
    """Zorunlu başlangıç verisi: kategoriler, mağazalar, admin."""
    categories = ["Telefon", "Bilgisayar", "Oyun", "Elektronik", "Ev & Yaşam", "Moda"]
    for name in categories:
        cur.execute("INSERT IGNORE INTO categories (name) VALUES (%s)", (name,))

    stores = [
        ("Trendyol", "https://www.trendyol.com"),
        ("Hepsiburada", "https://www.hepsiburada.com"),
        ("Amazon", "https://www.amazon.com.tr"),
        ("Teknosa", "https://www.teknosa.com"),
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
        ("Sistem Yöneticisi", "admin@pricewise.com", hash_password("admin123")),
    )


def seed_mock(cur):
    """Test verisi: örnek ürünler, mağaza fiyatları, 30 günlük geçmiş, sipariş ve alarm."""
    cur.execute("SELECT id, name FROM categories")
    cat_map = {row["name"]: row["id"] for row in cur.fetchall()}

    cur.execute("SELECT id, name, base_url FROM stores")
    stores = cur.fetchall()

    sample_products = [
        ("Telefon", "iPhone 16 128GB Siyah", "Apple", "MYE73TU/A", 58000, {"ram": "8GB", "storage": "128GB"}),
        ("Telefon", "Samsung Galaxy S24 256GB", "Samsung", "SM-S921B", 42000, {"ram": "8GB", "storage": "256GB"}),
        ("Bilgisayar", "MacBook Air M3 16GB 256GB", "Apple", "MC8G4TU/A", 47000, {"ram": "16GB", "ssd": "256GB"}),
        ("Bilgisayar", "Lenovo ThinkPad E16", "Lenovo", "21JN004QTX", 31000, {"ram": "16GB", "ssd": "512GB"}),
        ("Oyun", "PlayStation 5 Slim 1TB", "Sony", "CFI-2000", 26500, {"storage": "1TB"}),
        ("Elektronik", "Sony WH-1000XM5 Kulaklık", "Sony", "WH1000XM5B", 13500, {"type": "ANC"}),
    ]

    random.seed(42)  # Her çalışmada aynı test verisini üretir
    now = datetime.datetime.now()

    for idx, (cat_name, name, brand, code, base_price, specs) in enumerate(sample_products, start=1):
        cur.execute(
            """
            INSERT IGNORE INTO products (category_id, name, brand, model_code, specs)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (cat_map[cat_name], name, brand, code, json.dumps(specs, ensure_ascii=False)),
        )
        cur.execute("SELECT id FROM products WHERE model_code = %s", (code,))
        product_id = cur.fetchone()["id"]

        for store in stores:
            external_id = f"{store['name'].lower()}-{idx}"
            price = round(base_price * random.uniform(0.92, 1.08), 2)
            url = f"{store['base_url']}/urun/{external_id}"

            cur.execute(
                """
                INSERT IGNORE INTO product_listings
                  (product_id, store_id, external_id, url, current_price, in_stock)
                VALUES (%s, %s, %s, %s, %s, TRUE)
                """,
                (product_id, store["id"], external_id, url, price),
            )
            cur.execute(
                "SELECT id FROM product_listings WHERE store_id = %s AND external_id = %s",
                (store["id"], external_id),
            )
            listing_id = cur.fetchone()["id"]

            # Sadece geçmişi boşsa 30 günlük fiyat eğrisi ekle (tekrar çalışınca şişmesin)
            cur.execute("SELECT COUNT(*) AS c FROM price_history WHERE listing_id = %s", (listing_id,))
            if cur.fetchone()["c"] == 0:
                hist_price = base_price
                for day in range(30, 0, -1):
                    hist_price = round(max(1.0, hist_price * random.uniform(0.97, 1.03)), 2)
                    recorded_at = now - datetime.timedelta(days=day)
                    cur.execute(
                        "INSERT INTO price_history (listing_id, price, recorded_at) VALUES (%s, %s, %s)",
                        (listing_id, hist_price, recorded_at),
                    )
                cur.execute(
                    "INSERT INTO price_history (listing_id, price, recorded_at) VALUES (%s, %s, %s)",
                    (listing_id, price, now),
                )

        # Ürün tablosundaki min_price önbelleğini gerçek en düşük fiyatla güncelle
        cur.execute(
            """
            UPDATE products
            SET min_price = (
              SELECT MIN(current_price) FROM product_listings
              WHERE product_id = %s AND in_stock = TRUE
            )
            WHERE id = %s
            """,
            (product_id, product_id),
        )

    # Örnek normal kullanıcı + 1 fiyat alarmı + 1 sipariş
    cur.execute(
        """
        INSERT IGNORE INTO users (full_name, email, password_hash, role)
        VALUES (%s, %s, %s, 'user')
        """,
        ("Test Kullanıcı", "test@pricewise.com", hash_password("test123")),
    )
    cur.execute("SELECT id FROM users WHERE email = 'test@pricewise.com'")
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
