# 01 — Frontend Modülü (Berat — React 19 + TypeScript + Vite)

## 1. Modülün Amacı ve Sorumluluğu
Kullanıcının etkileşime girdiği açılış sayfası (Landing), giriş/kayıt ekranı ve kullanıcı panelini (ürün arama, mağaza fiyat karşılaştırma, 30 günlük fiyat geçmişi, fiyat alarmı, sipariş/CSV dışa aktarma ve canlı WebSocket bildirimleri) sunar. Kök dizindeki `src/` altında React 19 + TypeScript SPA olarak çalışır. `src/client.ts` üzerinden Modül 2 (FastAPI Backend) ile doğrudan HTTP ve WebSocket bağlantısı kurar.

---

## 2. Dosya ve Kod Akışı
- **`index.html` & `src/main.tsx`:** Uygulama giriş noktası; `#root` elemanına `<App />` bileşenini bağlar.
- **`src/client.ts`:** Backend (`http://127.0.0.1:8000` veya `VITE_API_BASE_URL`) için `fetch` ve `WebSocket` istemcisi. Bellek içi `token` değişkeniyle `Bearer` JWT taşır; auth, katalog, karşılaştırma, geçmiş, sipariş, CSV indirme (`download`), alarm CRUD ve `/ws/alerts` (`listen`) fonksiyonlarını dışa aktarır.
- **`src/App.tsx`:** Açılış ekranı ve `showAuth` / `showDashboard` state bayraklarıyla ekran geçiş yöneticisi (Landing sayfasındaki arama kutusu ve kategoriler hâlâ yerel/statik).
- **`src/Auth.tsx`:** `apiRegister(email, password)` ve `apiLogin(email, password)` çağrılarını yapar; en az 10 karakter şifre doğrulaması uygular, başarılı girişte `onLogin()` ile panele geçer.
- **`src/Dashboard.tsx`:** Ana kullanıcı paneli. Açılışta `apiCategories`, `apiOrders`, `apiAlerts`, `me` çağrılarını yapar ve `listen()` ile WebSocket'e bağlanır. Arama/kategori/sıralama değişimlerinde `apiSearch` çalıştırır; ürün detayında `apiDetail` + `apiHistory`, karşılaştırmada `apiCompare`, siparişte `apiCheckout` (`listing_id` ile) ve alarmda `apiCreateAlert` / `apiRemoveAlert` kullanır.

**Çalışma Sırası:**
1. `App.tsx` -> "Giriş Yap / Kayıt Ol" -> `Auth.tsx` -> `POST /auth/login` (JWT `src/client.ts` belleğine yazılır) -> `Dashboard.tsx`.
2. `Dashboard.tsx` açılır -> `/categories`, `/products`, `/orders`, `/alerts`, `/auth/me` çekilir ve `ws://.../ws/alerts` oturumu açılır.
3. Kullanıcı ürün kartına tıklar -> `openProduct()` paralel olarak `GET /products/{id}` (mağaza ilanları) ve `GET /products/{id}/history?days=30` yükler -> kullanıcı buradan en uygun stoklu ilanla `POST /orders` veya hedef fiyatla `POST /alerts` oluşturabilir.

---

## 3. Girdi / Çıktı (I/O) ve Veri Yapıları
- **Girdi:**
  1. Backend REST JSON yanıtları (`Page`, `Detail`, `Comparison`, `Point[]`, `Order[]`, `Alert[]`, `Category[]`, `User`) ve WebSocket JSON bildirimleri.
  2. Kullanıcı form girdileri ve yalnızca yerel tercihler için `localStorage` (`followedProducts`, `compareProducts`, `userProfile`).
- **Çıktı:** Backend'e giden JSON HTTP istekleri (`Authorization: Bearer <jwt>`), WebSocket ilk frame'inde ham JWT string, `/orders/export` üzerinden indirilen `orders.csv` ve DOM render çıktısı.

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

## 4. Diğer Modüllerle Entegrasyon (Mevcut vs. Olması Gereken)

### Mevcut Durum
- **Modül 2 (Backend) ile bağlı:** `src/client.ts` üzerinden tüm temel akışlar (Kayıt/Giriş, Ürün Arama/Detay/Karşılaştırma/Geçmiş, Sipariş + CSV, Fiyat Alarmı ve WebSocket) FastAPI uç noktalarına bağlanmış durumda.
- `followedProducts` (takip listesi) ve `userProfile` (telefon/bildirim tercihleri) Backend'de karşılığı olmadığı için `localStorage`'da tutuluyor.

### Olması Gereken Bağlantı
- Çalışma ortamında Backend (`http://127.0.0.1:8000`) ve Frontend (`http://localhost:5173`) eşzamanlı çalışmalı; `backend/.env` içinde `ALLOWED_ORIGINS=["http://localhost:5173"]` tanımlı olmalıdır.
- WebSocket `listen()` bağlantısında el sıkışma mesajı (`type === 'ready'`) filtrelenip sadece gerçek fiyat alarmları (`type === 'price_alert'`) gösterilmelidir:

```ts
// src/Dashboard.tsx — Olması gereken WebSocket bildirim filtresi
const socket = listen((data: any) => {
  if (data?.type !== 'price_alert') return
  setNotifications((prev) => [
    `${data.product_name}: ${data.current_price} TL (Hedef: ${data.target_price} TL)`,
    ...prev,
  ])
})
```

---

## 5. Entegrasyon Riskleri / Uyuşmazlıklar
1. **Ulaşılamayan `Fiyat Alarmlarım` Sayfası:** `Dashboard.tsx` (satır 953) içinde `activePage === 'Fiyat Alarmlarım'` görünümü ve `removeMyAlert()` fonksiyonu yazılmış; ancak yan menüdeki `menuItems` dizisine (`Dashboard.tsx:143-150`) `'Fiyat Alarmlarım'` öğesi eklenmediği için kullanıcı bu ekrana geçip alarmlarını listeleyemiyor veya silemiyor.
2. **WebSocket `ready` Mesajının Sahte Bildirim Üretmesi:** Backend `/ws/alerts` bağlandığında el sıkışma olarak `{"type": "ready"}` gönderir. `Dashboard.tsx:257-262` bunu filtrelemediği için panel açılır açılmaz `"Yeni fiyat bildirimi geldi."` şeklinde sahte bildirim düşer.
3. **Sayfa Yenilemede (`F5`) Oturum ve Karşılaştırma Verisi Kaybı:** `src/client.ts` JWT token'ı yalnızca bellekte (`let token = ''`) saklar; `F5` yapıldığında kullanıcı açılış ekranına düşer. Ayrıca `compareProducts` ID'leri `localStorage`'dan gelse de `comparisonData` yeniden açılışta API'den tekrar çekilmediği için mağaza fiyatları boş görünür.
4. **Açılış Sayfası (`App.tsx`) Bağlantısızlığı ve Gereksiz Paketler:** `src/App.tsx` arama kutusu hâlâ `alert()` gösterir ve kategorileri sabittir. `package.json` içine eski yerel sunucu denemesinden kalan kullanılmayan `express` ve `cors` paketleri girmiştir; ayrıca grafik kütüphanesi (Chart.js) kurulmadığı için fiyat geçmişi liste olarak gösterilir.
5. **WebSocket Origin Eşleşmesi:** Backend `WebSocketManager` `Origin` başlığını `ALLOWED_ORIGINS` ile birebir karşılaştırır; tarayıcı `http://127.0.0.1:5173` yerine `http://localhost:5173` ile açılmazsa WebSocket `1008` koduyla kapanır.
