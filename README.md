# PriceWise — Fiyat Karşılaştırma ve Takip Platformu

Farklı mağazalardaki ürün fiyatlarını karşılaştıran, Google Shopping TR üzerinden canlı mağaza araması yapan ve hedef fiyat alarmı sunan tam yığın web uygulaması.

## Mimari

- **`src/` (Frontend):** React 19 + TypeScript + Vite SPA (`App.tsx`, `Auth.tsx`, `Dashboard.tsx`, `client.ts`).
- **`backend/` (API & Real-Time):** FastAPI, JWT + Argon2id kimlik doğrulama, katalog filtreleme/sıralama, canlı ürün kataloğa ekleme (`POST /products/import-live`), profil güncelleme (`PATCH /auth/me`), TCP fiyat olayı dinleyicisi (`127.0.0.1:9000`) ve WebSocket bildirimleri (`/ws/alerts`).
- **`database/` (Veritabanı):** MySQL 8 şeması (`schema.sql`), başlangıç/mock verisi (`seed.py`) ve parametreli repository katmanı (`repository.py`).
- **`scraper/` (Canlı Veri & Eşleştirme):** SerpApi Google Shopping TR sağlayıcısı, veri temizleyici, ürün eşleştirici, fiyat/geçmiş analiz servisleri ve katalog senkronizasyon köprüsü (`run_sync.py`).
- **`api/` & `vercel.json` (Deploy):** Vercel üzerinde Vite statik arayüz + `/api/*` altında çalışan FastAPI serverless sarmalayıcı.

## Yerelde Çalıştırma

### 1. Hızlı Başlangıç (Mock Modu — MySQL Gerekmeden)

```bash
# Backend kurulumu
python -m venv backend/.venv
backend\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
backend\.venv\Scripts\python.exe backend/setup_local.py

# Backend sunucusunu başlat (http://127.0.0.1:8000)
backend\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload

# Frontend sunucusunu başlat (http://localhost:5173)
npm install
npm run dev
```

### 2. MySQL Modu (Kalıcı Veritabanı)

1. Kök `.env.example` dosyasını `.env` olarak kopyalayıp MySQL bilgilerini gir (`DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`).
2. `database/schema.sql` şemasını MySQL 8'de çalıştır ve başlangıç verisini yükle:
   ```bash
   backend\.venv\Scripts\python.exe database/seed.py --mock
   ```
3. `backend/.env` içinde `REPOSITORY_MODE=mysql` yap ve sunucuyu başlat.

### 3. Canlı Mağaza Araması (SerpApi)

- Kök `.env` veya `scraper/.env` içine `SERPAPI_KEY=<anahtar>` ekle.
- Katalog senkronizasyonu:
  ```bash
  # Önizleme
  backend\.venv\Scripts\python.exe -m scraper.run_sync
  # DB'ye yaz + fiyat değiştiyse TCP alarmı gönder
  backend\.venv\Scripts\python.exe -m scraper.run_sync --apply
  ```

## Testler ve Doğrulama

```bash
# Backend testleri
backend\.venv\Scripts\python.exe -m pytest backend/tests -q

# Frontend derleme ve lint
npm run build
npm run lint
```

## Demo Hesapları

- **Demo Kullanıcı:** `demo@example.com` / `DemoPass123!`
- **Admin:** `admin@example.com` (`mock` modunda `backend/.env` içindeki `MOCK_PASSWORD` veya Vercel'de `DemoPass123!`; MySQL `seed.py` ile `AdminPass123!`)
