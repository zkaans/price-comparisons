# 03 — Veritabanı ve Veri Katmanı Modülü (Kaan — MySQL 8 + PyMySQL)

## 1. Modülün Amacı ve Sorumluluğu
Sistemin tüm kalıcı verisini (kullanıcılar, kategoriler, mağazalar, ürünler, mağaza ilanları, fiyat geçmişi, siparişler ve fiyat alarmları) MySQL 8 üzerinde ilişkisel kısıtlar ve transaction kilitleriyle (`SELECT ... FOR UPDATE`) yönetir. Hem Backend API'nin ihtiyaç duyduğu 20 sözleşme fonksiyonunu hem de Scraper'ın ilan/mağaza/fiyat kaydetmesi için gereken `upsert_listing`, `get_or_create_store` ve ürün CRUD fonksiyonlarını saf SQL (`PyMySQL`) ile sağlar.

---

## 2. Dosya ve Kod Akışı
- **`database/schema.sql`:** `pricewise` veritabanını (`utf8mb4_turkish_ci`) ve 9 tabloyu (`users`, `categories`, `stores`, `products`, `product_listings`, `price_history`, `orders`, `order_items`, `price_alerts`), `DECIMAL(14,2)`/`DECIMAL(22,2)` para tiplerini, `CHECK (> 0)` kısıtlarını, `FULLTEXT` ve bileşik indeksleri, ayrıca tekrarlı bekleyen alarmları engelleyen `pending_key` hesaplanmış sütununu (`GENERATED STORED`) oluşturur.
- **`database/connection.py`:** Import anında kök `.env` dosyasını `python-dotenv` ile yükler; `get_connection()` ile ortam değişkenlerinden (`DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`) MySQL bağlantısı açar (`DictCursor`, UTC zaman dilimi `SET time_zone = '+00:00'`), bağlantı hatalarını `ConnectionError`'a çevirir.
- **`database/repository.py`:** `_db_cursor(commit=...)` context manager'ı ile otomatik commit/rollback yönetir.
  - *Backend Sözleşmesi (20 fonksiyon):* `create_user`, `get_user_by_email`, `get_user_by_id`, `update_user_profile`, `get_categories`, `get_products`, `get_product_by_id`, `import_live_product`, `get_product_prices`, `get_listing_by_id`, `update_listing_price`, `get_price_history`, `create_order` (sıralı `FOR UPDATE` satır kilidi ile deadlock önlemeli), `get_user_orders`, `get_order_by_id`, `update_order_status`, `create_alert`, `get_user_alerts`, `delete_alert`, `claim_matching_alerts` (atomik alarm yakalama).
  - *Ürün Yönetimi & Scraper Yazma (5 fonksiyon):* `create_product`, `update_product`, `soft_delete_product`, `upsert_listing`, `get_or_create_store`.
- **`database/seed.py`:** Argon2id (`pwdlib`) şifre hash'leriyle zorunlu başlangıç verilerini (6 kategori, 5 mağaza, `admin@example.com`) ve `--mock` bayrağı verilirse 6 örnek ürün, 24 mağaza ilanı, 30 günlük fiyat geçmişi ve `demo@example.com` hesabını idempotent (`INSERT IGNORE`) olarak yükler.

**Çalışma Sırası:**
1. Kurulumda `schema.sql` MySQL 8 üzerinde çalıştırılır -> ardından `python database/seed.py --mock` ile başlangıç verisi basılır.
2. Çalışma anında Scraper `get_or_create_store` + `upsert_listing(...)` ile ilan fiyatını günceller ve fiyat değişmişse `price_history` kaydı açar -> Backend ise `RealRepositoryAdapter` üzerinden 20 okuma/yazma fonksiyonunu çağırır (`update_listing_price` admin/demo güncellemelerinde de `Event` döner).

---

## 3. Girdi / Çıktı (I/O) ve Veri Yapıları
- **Girdi:** Ortam değişkenleri (`DB_*`), `seed.py` için `--mock` CLI argümanı, Backend ve Scraper'dan gelen Python fonksiyon parametreleri (`int`, `str`, `Decimal`, `list[dict]`).
- **Çıktı:** Backend sözleşmesine (`backend/DATABASE_CONTRACT.md`) uygun Python `dict` / `list[dict]` nesneleri (`Decimal` fiyatlar, `timezone.utc` tarihler) ve sözleşmeli Python istisnaları (`KeyError` -> kayıt yok, `ValueError` -> çakışma/geçersiz durum, `ConnectionError` -> DB kapalı).

```python
# database/repository.py — Kritik arayüz imzaları ve dönüş yapıları
def create_order(user_id: int, items: list[dict]) -> dict:
    # Girdi items: [{"listing_id": 1, "quantity": 2}]
    # Çıktı: {"id": 10, "user_id": 2, "created_at": datetime(..., tzinfo=utc),
    #         "status": "PENDING", "total_amount": Decimal("129998.00"), "items": [...]}

def claim_matching_alerts(product_id: int) -> list[dict]:
    # Çıktı: [{"id": 1, "user_id": 2, "product_id": 1, "product_name": "iPhone 17",
    #          "target_price": Decimal("58000.00"), "is_triggered": True, "current_price": Decimal("57500.00")}]

def upsert_listing(
    store_id: int, external_id: str, url: str,
    current_price: float | Decimal, in_stock: bool = True, product_id: int | None = None
) -> dict:
    # Çıktı: {"listing_id": 12, "product_id": 1, "store_id": 3,
    #         "old_price": Decimal("64999.00") | None, "new_price": Decimal("59999.00")}
```

---

## 4. Diğer Modüllerle Entegrasyon

### Mevcut Durum
- **Modül 2 (Backend) ile tam uyumlu:** `database/repository.py` içindeki 20 fonksiyonun tamamı `backend.repositories.interfaces.Repository` protokolüyle birebir eşleşiyor (`RealRepositoryAdapter` imza testinden sıfır hatayla geçiyor).
- **Modül 4 (Scraper) ile bağlı:** `scraper/run_sync.py --apply`, `get_products()`, `get_or_create_store()` ve `upsert_listing()` fonksiyonlarını doğrudan çağırıyor; `backend/demo_client.py` ise `mysql` modda `update_listing_price()` kullanıyor.

```python
from database.repository import get_or_create_store, upsert_listing

store_id = get_or_create_store("Trendyol")
res = upsert_listing(
    store_id=store_id,
    external_id="sync-1-6",                      # sabit (product_id, store_id) anahtarı
    url="https://www.trendyol.com/urun-123",
    current_price=result_price,                  # Decimal("59999.00")
    in_stock=True,
    product_id=1,
)
# res["old_price"] is not None ve res["new_price"] != res["old_price"] ise Backend TCP:9000'e Event yolla
```

---

## 5. Kalan Sınırlar / Bilinen Notlar
1. **Bağlantı Havuzu (Connection Pool) ve Bulut SSL:** `get_connection()` çağrı başına doğrudan bağlantı açar ve varsayılan olarak SSL parametresi geçmez. Yerel MySQL 8 için yeterlidir; bulut MySQL (Aiven, TiDB Cloud vb.) bağlanacaksa `ssl` parametresi eklenmelidir.
2. **`schema.sql` Tekrar Çalıştırma Davranışı:** `schema.sql` içinde `DROP TABLE IF EXISTS` / `CREATE TABLE IF NOT EXISTS` yoktur; sıfırdan kurulum için önce `DROP DATABASE IF EXISTS pricewise;` çalıştırılmalıdır.
3. **Uzun SerpApi URL'leri:** `product_listings.url` sütunu `VARCHAR(1000)` tanımlıdır; aşırı uzun yönlendirme linklerinde kısaltma/genişletme gerekebilir.
4. **Atıl `products.min_price` ve `FULLTEXT` İndeksi:** `upsert_listing` ve `update_listing_price`, `products.min_price` sütununu güncel tutar; ancak Backend `ProductService.search()` aramayı ve minimum fiyatı Python tarafında hesaplamaya devam eder.
