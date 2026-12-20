# PriceWise — Entegrasyon ve Deploy Raporu

## 1. Canlı Sistem ve Demo Hesaplar
- **Canlı Adres (Vercel Production):** https://price-comparisons.vercel.app
- **API Sağlık Kontrolü:** https://price-comparisons.vercel.app/api/health
- **Demo Kullanıcı (Vercel & Yerel MySQL):** `demo@example.com` / `DemoPass123!`
- **Admin Kullanıcı:**
  - Vercel (`mock` modu): `admin@example.com` / `DemoPass123!`
  - Yerel MySQL (`database/seed.py --mock`): `admin@example.com` / `AdminPass123!`

> Vercel dağıtımı dışarıda bulut MySQL sunucusu gerektirmeden çalışması için `REPOSITORY_MODE=mock` modunda ayağa kaldırıldı. Yerelde MySQL 8 ile `REPOSITORY_MODE=mysql` ve canlı TCP alarm akışı çalışır.

---

## 2. Modüller Nereden Nereye Bağlandı?

```text
[4. Scraper — Sinan]
  scraper/run_sync.py (--apply, --product-id)
    ├── database/repository.py :: get_products()          (aktif katalog ürünlerini okur)
    ├── scraper/services/query_builder.py                 (specs'ten arama sorgusu üretir)
    ├── scraper/services/comparison_service.py            (SerpApi + temizleme + eşleştirme)
    ├── database/connection.py :: SELECT id, name stores  (kayıtlı mağaza ID'lerini eşler)
    ├── database/repository.py :: upsert_listing()        (ilan + price_history yazar)
    └── TCP 127.0.0.1:9000 -> price_updated JSON          (fiyat değiştiyse 3 denemeli bildirim)
                │
                ▼
[3. Database — Kaan] (database/connection.py, repository.py, schema.sql)
                ▲
                │ RealRepositoryAdapter (17 sözleşme fonksiyonu)
[2. Backend — Alp] (backend/main.py + Vercel sarmalayıcı api/index.py)
                ▲
                │ HTTP JSON (/api/* veya :8000/*) + WebSocket (/ws/alerts)
[1. Frontend — Berat] (src/client.ts, src/Auth.tsx, src/Dashboard.tsx)
```

---

## 3. Kimin Dosyasında Nerede Ne Değişiklik Yapıldı?

Mevcut kod yapısı ve testler bozulmadan yalnızca minimum ekleme/düzeltme yapıldı.

### 1. Kişi — Berat (`src/`)
- **`src/Dashboard.tsx`**
  - `menuItems` dizisine `{ name: 'Fiyat Alarmlarım', icon: '♧' }` eklendi; önceden yazılı olan ama menüde görünmeyen alarm listeleme/silme sayfası erişilebilir oldu.
  - WebSocket `listen()` callback içine `if (data?.type === 'ready') return` eklendi; bağlantı açılışındaki sahte `"Yeni fiyat bildirimi geldi."` uyarısı engellendi ve gerçek alarmlar `ürün: fiyat (Hedef: ...)` biçiminde gösterildi.
  - `Ürün Arama` çubuğuna **Canlı Mağaza Ara** butonu (`handleLiveSearch`) ve sonuç kartı eklendi; `GET /api/live-search?q=...` çıktısını (tam eşleşen `ranked_products`, yoksa yakın eşleşen `uncertain`) ucuzdan pahalıya sıralayıp mağaza linkleriyle gösterir.
- **`src/client.ts`**
  - `base` URL varsayılanı: yerelde (`vite`) `http://127.0.0.1:8000`, Vercel production derlemesinde (`import.meta.env.PROD`) `/api` olacak şekilde ayarlandı (`VITE_API_BASE_URL` verilirse onu kullanır).
  - `listen()` içinde göreli `/api` adresi kullanıldığında WebSocket bağlantısının `window.location.origin` üzerinden `wss://.../api/ws/alerts` kurması sağlandı.
  - `liveSearch(q)` eklendi (`GET /live-search?q=...`).

### 2. Kişi — Alp (`backend/`)
- **`backend/.env.example` (Yeni)**
  - `backend/setup_local.py` betiğinin aradığı eksik şablon eklendi (`APP_ENV`, `REPOSITORY_MODE`, `JWT_SECRET_KEY`, `TCP_SHARED_SECRET`, `MOCK_PASSWORD`, `ENABLE_TCP_SERVER`, `ALLOWED_ORIGINS`).
- **`backend/requirements.txt`**
  - `REPOSITORY_MODE=mysql` modunda `ModuleNotFoundError` olmaması için `pymysql>=1.1.0` ve `cryptography>=42.0.0` eklendi.
- **`backend/main.py`**
  - `os` import edildi; `lifespan` içinde mock JWT anahtarı yenilemesi `if cfg.repository_mode == "mock" and not os.getenv("VERCEL"):` yapıldı. Yerelde yeniden başlatmada eski token'ları geçersiz kılma davranışı korundu, Vercel serverless soğuk başlangıçlarında kullanıcı oturumlarının düşmesi önlendi.
- **`backend/routers/catalog.py`**
  - `GET /live-search?q=...` endpoint'i eklendi; Sinan'ın `PriceComparisonService().search(q)` servisini çağırır, `SERPAPI_KEY` yoksa temiz `503` döner.

### 3. Kişi — Kaan (`database/`)
- **`database/connection.py`**
  - Import anında kök `.env` dosyasını `python-dotenv` (`try/except ImportError`) ile otomatik okuyan 6 satır eklendi. `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` değerleri elle terminalde export edilmeden okunur.
- **`database/repository.py`**
  - Mevcut 21 fonksiyona dokunulmadan sona `get_or_create_store(name, base_url)` eklendi. Scraper'dan gelen ve `seed.py`'da olmayan mağazaların (örn. Trendyol, n11) `stores` tablosunda Foreign Key hatası vermeden ID almasını sağlar.
- **`database/requirements.txt`**
  - `python-dotenv>=1.0.0` eklendi.

### 4. Kişi — Sinan (`scraper/`)
- **`scraper/services/data_cleaner.py`** *(Sinan `72e4730` ile güncellendi)*
  - `detect_condition()` NFKD Unicode normalizasyonu (`ı -> i`), `"2.el"`/`"kullanilmis"` anahtar kelimeleri ve varsayılan `"new"` dönüşü eklendi. İkinci el / yenilenmiş / aksesuar / kiralık filtreleri korunur.
- **`scraper/services/query_builder.py` & `scraper/tests/test_query_builder.py`** *(Sinan `72e4730` — Yeni)*
  - Katalogdaki `products.specs` (`ram`, `ssd`/`storage`, `edition`) alanlarından `AdvancedProductMatcher` uyumlu arama sorgusu üretir.
- **`scraper/services/comparison_service.py`**
  - `HistoryAnalyzer` (`pandas`) import'u yalnızca `analyze_history()` içinde lazy-load olacak şekilde taşındı; böylece Vercel'de `/api/live-search` için ağır `pandas/numpy` paketine gerek kalmadı.
- **`scraper/run_sync.py`** *(Sinan `72e4730` sürümü birleştirildi)*
  - `scraper` -> `database` -> `backend` köprüsü (`--apply`, `--product-id`).
  - `get_products()` ile ürünleri okur, `build_search_query()` ile sorgu üretir (`Galaxy Tab` atlanır), `stores` tablosundaki kayıtlı mağazalar için `upsert_listing()` çağırır.
  - Fiyat değişmişse `127.0.0.1:9000` TCP portuna `\n` sonlandırmalı JSON `price_updated` olayı yollar (8192 byte sınırı, `busy` durumunda 3 deneme).
- **`scraper/README.md`** *(Sinan `72e4730`)*
  - Bölüm 14 (Database and Backend Integration) eklendi.

### Deploy Katmanı (Vercel)
- **`api/index.py` (Yeni):** `backend.main:app` uygulamasını Vercel Python serverless ortamında `/api` öneki altında çalıştıran ASGI sarmalayıcı (`StripApiPrefixMiddleware`, `ALLOWED_ORIGINS` otomatik Vercel domain ekleme ve lifespan atlanırsa lazy başlatma).
- **`vercel.json` (Yeni):** Vite statik frontend + `/api/*` Python function rewrite yönlendirmeleri.
- **`requirements.txt` (Yeni — kök dizin):** Vercel Python runtime bağımlılık listesi (`requests` dahil).
- **`.gitignore`:** `.vercel` eklendi.

---

## 4. Doğrulama Sonuçları
- `backend\.venv\Scripts\python.exe -m pytest backend/tests -q` -> **17 passed**
- `backend\.venv\Scripts\python.exe -m scraper.tests.test_advanced_matcher` -> **30/30 passed (100.0 %)**
- `backend\.venv\Scripts\python.exe -m scraper.tests.test_query_builder` -> **4/4 sorgu doğrulandı**
- `RealRepositoryAdapter()` imza eşleşme kontrolü -> **DB_ADAPTER_OK**
- `api/index.py` `TestClient` (`/api/health`, `/api/products`, `/api/auth/login`) -> **200 OK**
- `npm run build` (`tsc -b && vite build`) -> **Başarılı** (`dist/` üretildi)
- Canlı Vercel testi (`https://price-comparisons.vercel.app`) -> `/` `200`, `/api/health` `200 ok`, `/api/products` `200 (6 ürün)`, `/api/auth/login` `200`, `/api/auth/me` `200`

---

## 5. Yerelde Çalıştırma (Kısa Rehber)

**MySQL Modu (Tam Yerel):**
1. Kök `.env` oluşturup kendi `DB_PASSWORD` değerini yaz (`.env.example`'dan kopyala).
2. MySQL Workbench'te `database/schema.sql` çalıştır, ardından `backend\.venv\Scripts\python.exe database/seed.py --mock`.
3. `backend/.env` oluştur (`backend/.env.example`'dan kopyala), `REPOSITORY_MODE=mysql`, `JWT_SECRET_KEY` (32+ karakter), `TCP_SHARED_SECRET` (32+ karakter, farklı) doldur.
4. 3 terminalde başlat:
   - Backend: `backend\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload`
   - Frontend: `npm run dev` (`http://localhost:5173` adresinden aç)
   - Scraper köprüsü (isteğe bağlı): `backend\.venv\Scripts\python.exe -m scraper.run_sync` (önizleme) veya `--apply` (DB'ye yaz + TCP bildir)

**Mock Modu (MySQL olmadan):**
- `backend/.env` içinde `REPOSITORY_MODE=mock` ve `MOCK_PASSWORD=DemoPass123!` bırak -> Backend ve Frontend hemen çalışır.

**Canlı Mağaza Aramasını (SerpApi) Aktif Etme:**
- Yerelde: kök `.env` veya `scraper/.env` içine `SERPAPI_KEY=<anahtar>` yaz.
- Vercel'de: `vercel env add SERPAPI_KEY production` (veya Vercel Dashboard -> Settings -> Environment Variables -> `SERPAPI_KEY`) ekleyip yeniden deploy et.
