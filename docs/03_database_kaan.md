# 03 — Veritabanı ve Veri Katmanı Modülü (Kaan — MySQL 8 + PyMySQL)

## 1. Modülün Amacı ve Sorumluluğu
Sistemin tüm kalıcı verisini (kullanıcılar, kategoriler, mağazalar, ürünler, mağaza ilanları, fiyat geçmişi, siparişler ve fiyat alarmları) MySQL 8 üzerinde ilişkisel kısıtlar ve transaction kilitleriyle (`SELECT ... FOR UPDATE`) yönetir. Hem Backend API'nin ihtiyaç duyduğu 17 sözleşme fonksiyonunu hem de Scraper'ın ilan/fiyat kaydetmesi için gereken `upsert_listing` ve yönetici ürün CRUD fonksiyonlarını saf SQL (`PyMySQL`) ile sağlar.

---

## 2. Dosya ve Kod Akışı
- **`database/schema.sql`:** `pricewise` veritabanını (`utf8mb4_turkish_ci`) ve 9 tabloyu (`users`, `categories`, `stores`, `products`, `product_listings`, `price_history`, `orders`, `order_items`, `price_alerts`), `DECIMAL(14,2)`/`DECIMAL(22,2)` para tiplerini, `CHECK (> 0)` kısıtlarını, `FULLTEXT` ve bileşik indeksleri, ayrıca tekrarlı bekleyen alarmları engelleyen `pending_key` hesaplanmış sütununu (`GENERATED STORED`) oluşturur.
- **`database/connection.py`:** `get_connection()` ile ortam değişkenlerinden (`DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`) MySQL bağlantısı açar (`DictCursor`, UTC zaman dilimi `SET time_zone = '+00:00'`), bağlantı hatalarını `ConnectionError`'a çevirir.
- **`database/repository.py`:** `_db_cursor(commit=...)` context manager'ı ile otomatik commit/rollback yönetir.
  - *Backend Sözleşmesi (17 fonksiyon):* `create_user`, `get_user_by_email`, `get_user_by_id`, `get_categories`, `get_products`, `get_product_by_id`, `get_product_prices`, `get_listing_by_id`, `get_price_history`, `create_order` (sıralı `FOR UPDATE` satır kilidi ile deadlock önlemeli), `get_user_orders`, `get_order_by_id`, `update_order_status`, `create_alert`, `get_user_alerts`, `delete_alert`, `claim_matching_alerts` (atomik alarm yakalama).
  - *Ürün Yönetimi & Scraper Yazma (4 fonksiyon):* `create_product`, `update_product`, `soft_delete_product`, `upsert_listing`.
- **`database/seed.py`:** Argon2id (`pwdlib`) şifre hash'leriyle zorunlu başlangıç verilerini (6 kategori, 5 mağaza, `admin@example.com`) ve `--mock` bayrağı verilirse 6 örnek ürün, 24 mağaza ilanı, 30 günlük fiyat geçmişi ve `demo@example.com` hesabını idempotent (`INSERT IGNORE`) olarak yükler.

**Çalışma Sırası:**
1. Kurulumda `schema.sql` MySQL 8 üzerinde çalıştırılır -> ardından `python database/seed.py --mock` ile başlangıç verisi basılır.
2. Çalışma anında Scraper `upsert_listing(...)` ile ilan fiyatını günceller ve fiyat değişmişse `price_history` kaydı açar -> Backend ise `RealRepositoryAdapter` üzerinden 17 okuma/yazma fonksiyonunu çağırır.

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

## 4. Diğer Modüllerle Entegrasyon (Mevcut vs. Olması Gereken)

### Mevcut Durum
- **Modül 2 (Backend) ile tam uyumlu:** `database/repository.py` içindeki 17 fonksiyonun tamamı `backend.repositories.interfaces.Repository` protokolüyle birebir eşleşiyor (`RealRepositoryAdapter` imza testinden sıfır hatayla geçiyor).
- **Modül 4 (Scraper) ile henüz bağlanmadı:** `upsert_listing()` hazır, ancak `scraper/` içinde bu fonksiyonu çağıran bir köprü kodu yok.

### Olması Gereken Bağlantı
- **Modül 2'ye (Backend) bağlanma:** `backend/.env` içinde `REPOSITORY_MODE=mysql` yapılmalı ve DB kimlik bilgileri (`DB_HOST`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`) Backend çalışma ortamına aktarılmalıdır.
- **Modül 4'ten (Scraper) veri alma:** Scraper temizlediği ve eşleştirdiği her mağaza ilanını `upsert_listing` fonksiyonuna şu şekilde yazmalıdır (alarm tetiklemeyi `upsert_listing` yapmaz; dönen sözlükle Backend TCP portuna haber verilir):

```python
from database.repository import upsert_listing

res = upsert_listing(
    store_id=4,                                  # stores tablosundaki ID (örn. 4 = Hepsiburada)
    external_id="hb-iphone-17-128",              # mağaza bazında tekil ilan kodu
    url="https://www.hepsiburada.com/urun-123",
    current_price=result_price,                  # Decimal("59999.00")
    in_stock=True,
    product_id=1,                                # products tablosundaki eşleşen ürün ID'si
)
# res["old_price"] is not None ve res["new_price"] != res["old_price"] ise Backend TCP:9000'e Event yolla
```

---

## 5. Entegrasyon Riskleri / Uyuşmazlıklar
1. **`.env` Yükleme Kopukluğu (`os.getenv` vs `pydantic-settings`):** `database/connection.py`, `python-dotenv` (`load_dotenv()`) çağırmadan doğrudan `os.getenv("DB_PASSWORD", "root")` okuyor. Backend'in `Settings` sınıfı ise sadece `backend/.env` dosyasını kendi modeline okur, `os.environ` içine yazmaz. Yerel MySQL şifresi `root` değilse ve ortam değişkeni işletim sistemine export edilmemişse tüm API çağrıları `503 Database unavailable` döndürür.
2. **Bağlantı Havuzu (Connection Pool) Eksikliği:** `get_connection()` her sorguda yeni TCP bağlantısı açıp kapatıyor. Backend'in `ProductService.search()` metodu ürün başına ayrı fiyat sorgusu attığı için eşzamanlı isteklerde bağlantı gecikmesi veya `Too many connections` riski doğurur.
3. **Mağaza (`stores`) Tablosu Eksik Kayıtları (`ForeignKey` Hatası):** `seed.py` yalnızca 5 mağaza (`Teknosa`, `MediaMarkt`, `Amazon`, `Hepsiburada`, `Vatan`) ekliyor. Scraper'ın `DataCleaner.STORE_MAPPING` içinde tanıdığı `Trendyol`, `PttAVM`, `Pazarama`, `n11`, `Apple`, `idefix` için `stores` tablosunda satır yoksa `upsert_listing` mağaza `store_id` bulamaz veya `fk_listings_store` hatası fırlatır (mağaza adından ID bulan/ekleyen `get_or_create_store(name, base_url)` fonksiyonu eklenmeli).
4. **`schema.sql` Tekrar Çalıştırma Davranışı:** `schema.sql` içinde `DROP TABLE IF EXISTS` veya `CREATE TABLE IF NOT EXISTS` bulunmadığı için mevcut `pricewise` şeması üzerine tekrar çalıştırılırsa `Table 'users' already exists` hatası verir; şema güncellemelerinde önce `DROP DATABASE IF EXISTS pricewise;` çalıştırılmalıdır.
5. **Atıl `products.min_price` ve `FULLTEXT` İndeksi:** `schema.sql` ve `upsert_listing`, `products.min_price` sütununu güncel tutuyor ve `FULLTEXT(name)` indeksine sahip; ancak Backend sözleşmesi `get_products()` çıktısında `min_price` istemeyip aramayı ve minimum fiyatı Python belleğinde hesapladığı için bu iki DB optimizasyonu şu an Backend tarafından kullanılmıyor.
