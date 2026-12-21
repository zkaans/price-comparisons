# 01 — Frontend Modülü (Berat — React 19 + TypeScript + Vite)

## 1. Modülün Amacı ve Sorumluluğu
Kullanıcının etkileşime girdiği açılış sayfası (Landing), giriş/kayıt ekranı ve kullanıcı panelini (ürün arama, canlı Google Shopping/SerpApi araması ve kataloğa ekleme, mağaza fiyat karşılaştırma, 30 günlük fiyat geçmişi, fiyat alarmı, profil düzenleme, admin fiyat güncelleme ve canlı WebSocket bildirimleri) sunar. Kök dizindeki `src/` altında React 19 + TypeScript SPA olarak çalışır. `src/client.ts` üzerinden Modül 2 (FastAPI Backend) ile doğrudan HTTP ve WebSocket bağlantısı kurar.

---

## 2. Dosya ve Kod Akışı
- **`index.html` & `src/main.tsx`:** Uygulama giriş noktası; `#root` elemanına `<App />` bileşenini bağlar.
- **`src/client.ts`:** Backend (`http://127.0.0.1:8000`, `VITE_API_BASE_URL` veya Vercel prod'da `/api`) için `fetch` ve `WebSocket` istemcisi. JWT token'ı `sessionStorage` (`pw_token`) ile korur; auth, profil güncelleme (`updateMe`), katalog/canlı arama (`liveSearch`, `importLiveProduct`), karşılaştırma, geçmiş, alarm CRUD, admin fiyat güncelleme (`updateListingPrice`) ve `/ws/alerts` (`listen`) fonksiyonlarını dışa aktarır.
- **`src/App.tsx`:** Açılış ekranı ve `showAuth` / `showDashboard` ekran geçiş yöneticisi. Sayfa yenilendiğinde (`F5`) `hasToken()` + `me()` ile oturumu korur; `"Ücretsiz Kayıt Ol"` doğrudan kayıt sekmesini açar.
- **`src/Auth.tsx`:** `apiRegister(email, password)` ve `apiLogin(email, password)` çağrılarını yapar; en az 10 karakter şifre doğrulaması ve satır içi hata/başarı bildirimi kullanır (native `alert()` kaldırıldı).
- **`src/Dashboard.tsx`:** Ana kullanıcı paneli (`Genel Bakış`, `Ürün Arama`, `Fiyat Karşılaştırma`, `Takip Ettiğim Ürünler`, `Fiyat Alarmlarım`, `Hesap Ayarları`). Açılışta `/categories`, `/alerts`, `/auth/me`, `/products` çağrılarını yapar ve `listen()` ile WebSocket'e bağlanır. `Ürün Arama`da kategori + min/max fiyat filtresi ve **Canlı Mağaza Ara** (tekil `+ Takip Et` veya toplu `+ Tümünü Kataloğa Ekle`) sunar. `admin` rolüyle girildiğinde ürün detayında mağaza fiyatını güncelleyip canlı alarm tetikleyebilen kontrol görünür.

**Çalışma Sırası:**
1. `App.tsx` -> "Giriş Yap / Kayıt Ol" -> `Auth.tsx` -> `POST /auth/login` (JWT `sessionStorage`'a yazılır) -> `Dashboard.tsx`.
2. `Dashboard.tsx` açılır -> `/categories`, `/products`, `/alerts`, `/auth/me` çekilir ve `ws://.../ws/alerts` oturumu açılır.
3. Kullanıcı ürün kartına tıklar -> `openProduct()` paralel olarak `GET /products/{id}` (mağaza ilanları + `difference_pct` fark rozetleri) ve `GET /products/{id}/history?days=30` yükler -> buradan hedef fiyatla `POST /alerts` oluşturabilir (admin ise mağaza fiyatını `PATCH /admin/listings/{id}` ile güncelleyebilir).

---

## 3. Girdi / Çıktı (I/O) ve Veri Yapıları
- **Girdi:**
  1. Backend REST JSON yanıtları (`Page`, `Detail`, `Comparison`, `Point[]`, `Alert[]`, `Category[]`, `User`, canlı arama JSON'u) ve WebSocket JSON bildirimleri.
  2. Kullanıcı form girdileri ve yerel listeler için `localStorage` (`followedProducts`, `compareProducts`) ile oturum için `sessionStorage` (`pw_token`).
- **Çıktı:** Backend'e giden JSON HTTP istekleri (`Authorization: Bearer <jwt>`), WebSocket ilk frame'inde ham JWT string ve DOM render çıktısı.

```ts
// src/Dashboard.tsx — Backend yanıtlarına uyarlanmış ana arayüzler
type Listing = {
  listing_id: number; store_id: number; store: string; url: string;
  current_price: string | null; in_stock: boolean; is_active: boolean; available: boolean
}

type Product = {
  id: number; name: string; category: string; category_id: number; brand: string;
  price: number | null; store: string | null; image: string; description: string; listingId: number | null
}

type Order = {
  id: number; created_at: string; status: string; total_amount: string;
  items: { listing_id: number; quantity: number; product_name: string; store: string; unit_price: string; line_total: string }[]
}

type PriceAlert = {
  id: number; product_id: number; product_name: string; target_price: string; is_triggered: boolean
}
```

---

## 4. Diğer Modüllerle Entegrasyon

### Mevcut Durum
- **Modül 2 (Backend) ile tam bağlı:** Kayıt/Giriş, Profil Güncelleme (`PATCH /auth/me`), Ürün Arama/Detay/Karşılaştırma/Geçmiş, Canlı Mağaza Araması + Kataloğa Ekleme (`GET /live-search`, `POST /products/import-live`), Fiyat Alarmı CRUD, Admin Fiyat Güncelleme (`PATCH /admin/listings/{id}`) ve WebSocket (`/ws/alerts`) aktif çalışıyor.
- `Siparişlerim` sekmesi fiyat karşılaştırma ürünü kapsamı dışında kaldığı için UI'dan kaldırıldı (Backend `/orders` ve CSV export ders isterleri için korunuyor).
- `followedProducts` ve `compareProducts` listeleri `localStorage`'da tutulur; sayfa yenilendiğinde `comparisonData` API'den otomatik tekrar çekilir.
- WebSocket `listen()` bağlantısında el sıkışma mesajı (`type === 'ready'`) filtrelenir; gerçek alarm geldiğinde `🔔 Canlı Bildirimler` banner'ı açılır, alarmlar ve ürün fiyatları otomatik yenilenir.

---

## 5. Kalan Sınırlar / Bilinen Notlar
1. **WebSocket Origin Eşleşmesi:** Yerelde tarayıcı adresi `backend/.env` içindeki `ALLOWED_ORIGINS` ile birebir eşleşmelidir (`http://localhost:5173` / `http://127.0.0.1:5173`); aksi halde WebSocket `1008` ile kapanır.
2. **Vercel Serverless Kısıtı:** Vercel prod ortamında Python serverless kalıcı WebSocket desteklemediği için canlı `🔔` bildirimler yalnızca yerel ortamda çalışır.
3. **Fiyat Geçmişi Görünümü:** Harici grafik kütüphanesi eklenmediği için 30 günlük fiyat geçmişi kronolojik liste olarak gösterilir.
