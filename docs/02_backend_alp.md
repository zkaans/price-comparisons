# 02 — Backend Modülü (Alp — Python FastAPI + TCP / WebSocket)

## 1. Modülün Amacı ve Sorumluluğu
Sistemin merkezi iş mantığı, kimlik doğrulama (Argon2id + HS256 JWT), REST API ve gerçek zamanlı bildirim katmanıdır. İstemciye (Frontend) ürün arama, mağaza fiyat karşılaştırma, sipariş ve fiyat alarmı uç noktalarını sunar; aynı zamanda arka planda yerel bir TCP sunucusu (`127.0.0.1:9000`) ve işçi thread'ler (`AlertWorker`) çalıştırarak fiyat düşüşlerinde eşleşen alarmları WebSocket üzerinden anlık olarak kullanıcıya iter.

---

## 2. Dosya ve Kod Akışı
- **`backend/main.py`:** ASGI giriş noktası (`create_app`, `lifespan`). Başlangıçta `REPOSITORY_MODE` değerine göre `MockRepository` veya `RealRepositoryAdapter` yükler, servisleri başlatır, `AlertWorker` thread'lerini ve `TCPServer` dinleyicisini ayağa kaldırır.
- **`backend/config.py` & `backend/schemas.py`:** `backend/.env` dosyasını doğrulayan `Settings` sınıfı ve tüm HTTP/TCP/WS giriş-çıkışlarını denetleyen katı Pydantic v2 modelleri (`Money`, `Product`, `Detail`, `Comparison`, `Order`, `Alert`, `Event`, `Notification`).
- **`backend/routers/catalog.py` & `private.py` & `main.py`:** Herkese açık katalog ve canlı arama uç noktaları (`/categories`, `/products`, `/products/{id}`, `/products/{id}/prices`, `/products/{id}/history`, `/live-search`) ve JWT korumalı özel/admin uç noktalar (`/auth/*`, `PATCH /auth/me`, `POST /products/import-live`, `/orders/*`, `/alerts/*`, `PATCH /admin/listings/{listing_id}`).
- **`backend/services/` (`accounts.py`, `catalog.py`, `orders.py`, `alerts.py`):** `ServiceMeta` metaclass'ı ile otomatik kayıt olan servis katmanı; şifre hashleme, profil güncelleme, arama/filtreleme, canlı ürün içe aktarma, sipariş durum makinesi (`TRANSITIONS`), CSV dışa aktarma ve alarm tetikleme mantığını yürütür.
- **`backend/algorithms/prices.py`:** Teklifleri normalize eder (`available = is_active and in_stock and price > 0`), `heapq.nsmallest` ile en ucuz `K` mağazayı ve en ucuz ilana göre yüzdelik farkı (`difference_pct`) hesaplar.
- **`backend/repositories/interfaces.py` & `adapter.py`:** 20 fonksiyonluk `Repository(Protocol)` sözleşmesi. `RealRepositoryAdapter`, `database.repository` modülünü dinamik import eder, parametre sayılarını doğrular ve Python hatalarını HTTP hatalarına (`KeyError->404`, `ValueError->409`, `ConnectionError->503`) çevirir.
- **`backend/sockets/` (`tcp.py`, `workers.py`, `hub.py`) & `demo_client.py`:** `TCPServer` port `9000`'den satır bazlı (`\n`) JSON fiyat olaylarını alıp `Queue(maxsize=512)` kuyruğuna koyar; `AlertWorker` kuyruktan okuyup `repo.claim_matching_alerts(product_id)` çağırır ve `WebSocketManager` (`/ws/alerts`) üzerinden ilgili kullanıcıya canlı JSON bildirimi gönderir. `backend/demo_client.py` hem `mock` hem `mysql` modda fiyat güncellemesi yapıp TCP portuna event göndererek bu zinciri canlı test eder.

**Çalışma Sırası:**
1. **HTTP Akışı:** `Router -> Depends(get_current_user) -> Service -> RealRepositoryAdapter -> database.repository -> Pydantic Schema -> JSON Response`.
2. **Canlı Alarm Akışı:** `Scraper TCP:9000 frame -> TCPServer.process() -> state.events Queue -> AlertWorker.run() -> NotificationService.claim() -> WebSocketManager.send() -> Tarayıcı WS`.

---

## 3. Girdi / Çıktı (I/O) ve Veri Yapıları
- **Girdi:**
  1. `backend/.env` yapılandırması (`REPOSITORY_MODE`, `JWT_SECRET_KEY`, `TCP_SHARED_SECRET`, `ALLOWED_ORIGINS`).
  2. Frontend'den gelen JSON HTTP istekleri + `Authorization: Bearer <jwt>` başlığı ve `/ws/alerts` ilk mesajında ham JWT.
  3. Scraper'dan `127.0.0.1:9000` TCP soketine gelen `\n` sonlandırmalı JSON `Event` satırı (+ `secret` alanı).
  4. `database.repository` katmanından dönen Python `dict` / `list[dict]` (`Decimal` ve timezone-aware `datetime` içeren).
- **Çıktı:** Pydantic ile serileştirilmiş JSON yanıtları (tüm para birimleri `"45000.00"` formatında `str`), `/orders/export` için UTF-8 BOM CSV dosyası, TCP yanıt kodları (`queued\n`, `denied\n`, `invalid\n`, `busy\n`, `too_large\n`) ve WebSocket bildirimleri.

```python
# backend/schemas.py — Kritik TCP Giriş (Event) ve WS Çıkış (Notification) şemaları
class Event(Update):
    event_id: str
    event: Literal["price_updated"]
    product_id: PositiveInt
    listing_id: PositiveInt
    store_id: PositiveInt
    old_price: Money          # JSON'da "49999.00" (gt > 0 zorunlu)
    new_price: Money          # JSON'da "44999.00" (gt > 0 zorunlu)
    timestamp: AwareDatetime  # Örn: "2026-12-18T15:30:00Z"

class Notification(BaseModel):
    type: Literal["price_alert"] = "price_alert"
    alert_id: int
    product_id: int
    product_name: str
    target_price: Money
    current_price: Money
    message: str = "The product reached your target price."
```

---

## 4. Diğer Modüllerle Entegrasyon

### Mevcut Durum
- **Modül 3 (Database) ile tam bağlı:** `REPOSITORY_MODE=mysql` yapıldığında `RealRepositoryAdapter` doğrudan `database.repository` içindeki 20 sözleşme fonksiyonunu bağlar.
- **Modül 1 (Frontend) ile tam bağlı:** `src/client.ts` tüm aktif REST ve `/ws/alerts` uçlarına bağlıdır (`backend/client.ts` kopyası temizlendi).
- **Modül 4 (Scraper) ile çift yönlü bağlı:** `GET /live-search` doğrudan `PriceComparisonService` çağırır; `scraper/run_sync.py --apply` ise DB'ye yazıp `127.0.0.1:9000` TCP portuna `price_updated` olayı yollar.

```json
{"secret":"<32+_KARAKTER_TCP_SHARED_SECRET>","event_id":"evt-101","event":"price_updated","product_id":1,"listing_id":3,"store_id":2,"old_price":"64999.00","new_price":"59999.00","timestamp":"2026-12-18T15:30:00+00:00"}
```

---

## 5. Kalan Sınırlar / Bilinen Notlar
1. **`ProductService.search()` N+1 Sorgu Yapısı:** `services/catalog.py` içindeki arama metodu `repo.get_products()` ile ürünleri çekip eşleşen her ürün için ayrı `repo.get_product_prices(pid)` çağırır. Küçük/orta öğrenci kataloğunda sorun çıkarmaz; yüksek hacimde SQL tarafına taşınabilir.
2. **Yeni İlanlarda `old_price: None` Kuralı:** `Event.old_price` alanı `Money` (`gt > 0`) zorunlu tutar; `scraper/run_sync.py` yalnızca fiyat değiştiğinde (`old_price is not None and old_price != new_price`) TCP olayı yollar.
3. **Vercel Serverless Kısıtları:** `api/index.py` Vercel'de `ENABLE_TCP_SERVER=false`, `workers=[]` ve varsayılan `REPOSITORY_MODE=mock` ile çalışır; TCP/WebSocket canlı alarm akışı yalnızca yerel sunucuda aktiftir.
