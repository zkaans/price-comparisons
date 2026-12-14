# PriceWise

Akakçe benzeri fiyat karşılaştırma, fiyat geçmişi takibi, fiyat alarmı ve sipariş sistemi.

## Mimari
- `frontend/` — React + TypeScript arayüz (1. Kişi)
- `backend/` — Python FastAPI sunucu (2. Kişi)
- `database/` — MySQL 8 şeması, seed ve Python veri katmanı (3. Kişi)
- `scraper/` — Python veri toplama ve fiyat analizi (4. Kişi)

## Veritabanı Kurulumu (Lokal MySQL 8)

1. **MySQL 8 Community Server** ve **MySQL Workbench** kur.
2. MySQL Workbench'te `database/schema.sql` dosyasını açıp çalıştır (`Ctrl+Shift+Enter`). `pricewise` veritabanı ve 9 tablo oluşur.
3. Python bağımlılıklarını kur ve başlangıç verisini yükle:

```powershell
pip install -r database/requirements.txt
$env:DB_PASSWORD="mysql_root_sifren"
python database/seed.py --mock
```

> Sadece zorunlu tabloları (kategoriler, mağazalar, admin) yüklemek için `--mock` olmadan çalıştır.
> Bağlantı değişkenleri için `.env.example` dosyasına bak (`DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`).

## Veri Katmanı Kullanımı (`database/repository.py`)

Backend ve Scraper doğrudan ham SQL yazmaz; aşağıdaki hazır fonksiyonları çağırır:

**Backend (2. Kişi):**
- `search_products(query=None, category_id=None, sort_by="price_asc")`
- `get_product_detail(product_id)` — ürün + ucuzdan pahalıya `listings[]` + `price_history[]`
- `create_product(...)`, `update_product(product_id, fields)`, `soft_delete_product(product_id)`
- `create_user(full_name, email, password_hash, role="user")`, `get_user_by_email(email)`
- `create_order(user_id, items)` — `items`: `[{"listing_id": 1, "quantity": 2}]`
- `update_order_status(order_id, status)`, `get_user_orders(user_id)`
- `create_price_alert(user_id, product_id, target_price)`, `get_user_alerts(user_id)`

**Scraper (4. Kişi):**
- `upsert_listing(store_id, external_id, url, current_price, in_stock=True, product_id=None)` — ilanı ekler/günceller, fiyat değiştiyse `price_history` yazar, `products.min_price` ve `price_alerts` kayıtlarını günceller.
