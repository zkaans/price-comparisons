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
  scraper/run_sync.py (--apply, --product-id, --interval)
    ├── database/repository.py :: get_products()          (aktif katalog ürünlerini okur)
    ├── scraper/services/query_builder.py                 (specs'ten arama sorgusu üretir)
    ├── scraper/services/comparison_service.py            (SerpApi + temizleme + eşleştirme)
    ├── database/repository.py :: get_or_create_store()   (kayıtlı/yeni mağaza ID'lerini eşler)
    ├── database/repository.py :: upsert_listing()        (sync-{product_id}-{store_id} ile ilan + price_history yazar)
    └── TCP 127.0.0.1:9000 -> price_updated JSON          (fiyat değiştiyse 3 denemeli bildirim)
                │
                ▼
[3. Database — Kaan] (database/connection.py, repository.py, schema.sql)
                ▲
                │ RealRepositoryAdapter (20 sözleşme fonksiyonu)
[2. Backend — Alp] (backend/main.py + Vercel sarmalayıcı api/index.py)
                ▲
                │ HTTP JSON (/api/* veya :8000/*) + WebSocket (/ws/alerts)
[1. Frontend — Berat] (src/client.ts, src/Auth.tsx, src/Dashboard.tsx)
```

---

## 3. Kimin Dosyasında Nerede Ne Değişiklik Yapıldı?

Mevcut kod yapısı ve testler bozulmadan yalnızca minimum ekleme/düzeltme yapıldı.

### 1. Kişi — Berat (`src/`)
- **`src/Dashboard.tsx` & `src/Dashboard.css`**
  - `menuItems` dizisine `{ name: 'Fiyat Alarmlarım', icon: '🔔' }` eklendi; WebSocket `listen()` içinde `type === 'ready'` filtrelendi ve gerçek alarmda `🔔 Canlı Bildirimler` banner'ı + otomatik alarm/fiyat yenilemesi eklendi.
  - Sahte/kapsam dışı UI parçaları (`Siparişlerim`, `Sipariş Ver`, sahte telefon/bildirim ayarları, karşılaştırmadaki ölü arama barı) kaldırıldı.
  - **Canlı Mağaza Ara** (`GET /live-search`), tekil (`+ Takip Et`) / toplu (`+ Tümünü Kataloğa Ekle`) kataloğa aktarma (`POST /products/import-live`), min/max fiyat filtresi, `(Stokta yok)` ve `+%` fark rozetleri, yan yana karşılaştırma ve `admin` rolü için satır içi `Fiyat Güncelle` (`PATCH /admin/listings/{id}`) eklendi.
  - Açık tema/kontrast ve arama çubuğu taşma/sıkışma hataları düzeltildi.
- **`src/App.tsx` & `src/Auth.tsx`**
  - Landing'deki sahte `alert()` arama çubuğu kaldırıldı; `"Ücretsiz Kayıt Ol"` doğrudan kayıt sekmesini açar; `F5` sonrası `sessionStorage` ile oturum korunur; Auth ekranındaki bloklayan `alert()` diyalogları satır içi mesajlara çevrildi.
- **`src/client.ts`**
  - `sessionStorage` (`pw_token`) oturum kalıcılığı, `updateMe`, `liveSearch`, `importLiveProduct`, `updateListingPrice` ve Vercel `/api` + `wss://` desteği eklendi.

### 2. Kişi — Alp (`backend/`)
- **`backend/.env.example` (Yeni)** & **`backend/requirements.txt`:** Eksik şablon, `pymysql`, `cryptography` ve `requests` eklendi.
- **`backend/main.py`, `backend/routers/` (`catalog.py`, `private.py`), `backend/services/`:**
  - `GET /live-search`, `POST /products/import-live`, `PATCH /auth/me` ve `PATCH /admin/listings/{listing_id}` (mock + MySQL ortak fiyat güncelleme + canlı alarm tetikleme) eklendi.
  - `lifespan` içinde mock JWT anahtarı yenilemesi `not os.getenv("VERCEL")` ile sınırlandı.
- **`backend/demo_client.py`:** Hem `mock` hem `mysql` modda fiyat güncelleyip gerçek TCP portuna (`9000`) event yollayacak şekilde güncellendi.
- **Temizlik:** Kullanılmayan `backend/client.ts` silindi.

### 3. Kişi — Kaan (`database/`)
- **`database/connection.py` & `database/requirements.txt`:** Kök `.env` otomatik yükleme (`python-dotenv`) eklendi.
- **`database/repository.py`:** `get_or_create_store`, `update_user_profile`, `import_live_product` ve `update_listing_price` eklendi (toplam 20 sözleşme fonksiyonu + 5 yardımcı/scraper fonksiyonu).

### 4. Kişi — Sinan (`scraper/`)
- **`scraper/services/data_cleaner.py`**, **`query_builder.py`**, **`comparison_service.py`:** NFKD Türkçe normalizasyon, `specs`-tabanlı sorgu üretimi ve `HistoryAnalyzer` (`pandas`) lazy-load eklendi.
- **`scraper/run_sync.py`:** Kök/`backend`/`scraper` `.env` yükleme, `get_or_create_store` ile yeni mağaza oluşturma, sabit `sync-{product_id}-{store_id}` ilan kimliği ve opsiyonel `--interval <saniye>` periyodik döngü eklendi.

### Deploy & Temizlik (Vercel / Kök)
- **`api/index.py`**, **`vercel.json`**, **`requirements.txt`:** Vercel Python serverless `/api` yönlendirmesi ve `SERPAPI_KEY` env ayarı tanımlandı.
- **`.gitignore` & `package.json`:** `.vercel`, `graphify-out/` eklendi; kullanılmayan Vite şablon varlıkları ve `express`/`cors` paketleri kaldırıldı.

---

## 4. Doğrulama Sonuçları
- `pytest backend/tests -q` -> **19 passed**
- `RealRepositoryAdapter()` imza eşleşme kontrolü -> **DB_ADAPTER_OK** (20/20 fonksiyon)
- `npm run build` (`tsc -b && vite build`) & `npm run lint` (`oxlint`) -> **0 hata**
- Uçtan uca tarayıcı testi (`http://127.0.0.1:5173`): Kayıt/giriş, `F5` oturum koruma, katalog/fiyat filtreleri, SerpApi canlı arama + tekil/çoklu ekleme, yan yana karşılaştırma ve TCP → `AlertWorker` → WebSocket canlı `🔔` alarm tetikleme doğrulandı.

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
