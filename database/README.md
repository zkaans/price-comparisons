# PriceWise — Veritabanı Katmanı (3. Kişi)

MySQL 8 şeması, seed scripti ve `backend/DATABASE_CONTRACT.md` ile uyumlu Python veri katmanı.

## Repo Yapısı
- Kök dizin (`src/`, `package.json`) — React + TypeScript arayüz (1. Kişi)
- `backend/` — Python FastAPI sunucu (2. Kişi)
- `database/` — MySQL 8 şeması, seed ve `repository.py` (3. Kişi)
- `scraper/` — Python veri toplama (4. Kişi)

## Kurulum (Lokal MySQL 8)

1. **MySQL 8 Community Server** ve **MySQL Workbench** kur.
2. Workbench'te `database/schema.sql` dosyasını açıp çalıştır (`Ctrl+Shift+Enter`).
3. Bağımlılıkları kur ve başlangıç verisini yükle:

```powershell
pip install -r database/requirements.txt
$env:DB_PASSWORD="mysql_root_sifren"
python database/seed.py --mock
```

> Dev hesapları (Argon2id hash): `admin@example.com` / `AdminPass123!` ve `demo@example.com` / `DemoPass123!`.
> Bağlantı değişkenleri için kökteki `.env.example` dosyasına bak (`DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`).

## Backend ile Bağlama (`REPOSITORY_MODE=mysql`)

`backend/.env` içinde `REPOSITORY_MODE=mysql` yap ve aynı Python ortamına `database/requirements.txt` paketlerini kur. `RealRepositoryAdapter`, `database/repository.py` içindeki 17 sözleşme fonksiyonunu otomatik bağlar.

## Scraper Kullanımı (4. Kişi)

- `upsert_listing(store_id, external_id, url, current_price, in_stock=True, product_id=None)`:
  İlanı ve fiyat değişim geçmişini commit eder, `products.min_price` alanını günceller.
  Alarm tetiklemez; commit sonrası `backend/SCRAPER_CONTRACT.md` formatında TCP port `9000`'e event gönderilir ve backend worker `claim_matching_alerts()` ile alarmları tetikler.
