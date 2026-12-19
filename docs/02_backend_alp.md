# 02 — Backend Modülü (Alp — Python FastAPI + TCP / WebSocket)

## 1. Modülün Amacı ve Sorumluluğu
Sistemin merkezi iş mantığı, kimlik doğrulama (Argon2id + HS256 JWT), REST API ve gerçek zamanlı bildirim katmanıdır. İstemciye (Frontend) ürün arama, mağaza fiyat karşılaştırma, sipariş ve fiyat alarmı uç noktalarını sunar; aynı zamanda arka planda yerel bir TCP sunucusu (`127.0.0.1:9000`) ve işçi thread'ler (`AlertWorker`) çalıştırarak fiyat düşüşlerinde eşleşen alarmları WebSocket üzerinden anlık olarak kullanıcıya iter.

---

## 2. Dosya ve Kod Akışı
- **`backend/main.py`:** ASGI giriş noktası (`create_app`, `lifespan`). Başlangıçta `REPOSITORY_MODE` değerine göre `MockRepository` veya `RealRepositoryAdapter` yükler, servisleri başlatır, `AlertWorker` thread'lerini ve `TCPServer` dinleyicisini ayağa kaldırır.
- **`backend/config.py` & `backend/schemas.py`:** `backend/.env` dosyasını doğrulayan `Settings` sınıfı ve tüm HTTP/TCP/WS giriş-çıkışlarını denetleyen katı Pydantic v2 modelleri (`Money`, `Product`, `Detail`, `Comparison`, `Order`, `Alert`, `Event`, `Notification`).
- **`backend/routers/catalog.py` & `private.py`:** Herkese açık katalog uç noktaları (`/categories`, `/products`, `/products/{id}`, `/products/{id}/prices`, `/products/{id}/history`) ve JWT korumalı özel uç noktalar (`/auth/*`, `/orders/*`, `/alerts/*`).
- **`backend/services/` (`accounts.py`, `catalog.py`, `orders.py`, `alerts.py`):** `ServiceMeta` metaclass'ı ile otomatik kayıt olan servis katmanı; şifre hashleme, arama/filtreleme, sipariş durum makinesi (`TRANSITIONS`), CSV dışa aktarma ve alarm tetikleme mantığını yürütür.
- **`backend/algorithms/prices.py`:** Teklifleri normalize eder (`available = is_active and in_stock and price > 0`), `heapq.nsmallest` ile en ucuz `K` mağazayı ve en ucuz ilana göre yüzdelik farkı (`difference_pct`) hesaplar.
- **`backend/repositories/interfaces.py` & `adapter.py`:** 17 fonksiyonluk `Repository(Protocol)` sözleşmesi. `RealRepositoryAdapter`, `database.repository` modülünü dinamik import eder, parametre sayılarını doğrular ve Python hatalarını HTTP hatalarına (`KeyError->404`, `ValueError->409`, `ConnectionError->503`) çevirir.
- **`backend/sockets/` (`tcp.py`, `workers.py`, `hub.py`):** `TCPServer` port `9000`'den satır bazlı (`\n`) JSON fiyat olaylarını alıp `Queue(maxsize=512)` kuyruğuna koyar; `AlertWorker` kuyruktan okuyup `repo.claim_matching_alerts(product_id)` çağırır ve `WebSocketManager` (`/ws/alerts`) üzerinden ilgili kullanıcıya canlı JSON bildirimi gönderir.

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

## 4. Diğer Modüllerle Entegrasyon (Mevcut vs. Olması Gereken)

### Mevcut Durum
- **Modül 3 (Database) bağlantısı kodda hazır:** `REPOSITORY_MODE=mysql` yapıldığında `RealRepositoryAdapter` doğrudan `database.repository` içindeki 17 fonksiyonu bağlar (ancak varsayılan mod `"mock"`).
- **Modül 1 (Frontend) ve Modül 4 (Scraper) henüz bağlanmadı:** `backend/client.ts` ve `TCPServer` hazır bekliyor fakat `src/` ve `scraper/` bu uçları çağırmıyor.

### Olması Gereken Bağlantı
- **Modül 3'ten (Database) veri alma/yazma:** `backend/.env` içinde `REPOSITORY_MODE=mysql` aktif edilmeli ve `database.repository` fonksiyonları (`get_products`, `create_order`, `claim_matching_alerts` vb.) üzerinden MySQL 8 ile çalışmalıdır.
- **Modül 1'e (Frontend) servis verme:** `ALLOWED_ORIGINS=["http://localhost:5173"]` tanımlanmalı; Frontend `backend/client.ts` fonksiyonlarıyla REST ve `/ws/alerts` uçlarına bağlanmalıdır.
- **Modül 4'ten (Scraper) olay alma:** Scraper DB güncellemesini bitirdikten sonra `127.0.0.1:9000` portuna aşağıdaki tek satırlık JSON çerçevesini göndermelidir:

```json
{"secret":"<32+_KARAKTER_TCP_SHARED_SECRET>","event_id":"evt-101","event":"price_updated","product_id":1,"listing_id":3,"store_id":2,"old_price":"64999.00","new_price":"59999.00","timestamp":"2026-12-18T15:30:00+00:00"}
```

---

## 5. Entegrasyon Riskleri / Uyuşmazlıklar
1. **Eksik `backend/.env.example` Nedeniyle `setup_local.py` Çökmesi:** `backend/setup_local.py`, `backend/.env.example` dosyasını okumaya çalışıyor ancak repoda bu dosya yok (sadece kök dizinde DB için `.env.example` var). `backend/.env` elle oluşturulmazsa `Settings()` zorunlu `jwt_secret_key` ve `allowed_origins` alanları yüzünden başlangıçta hata verir.
2. **Paket Ortamı Uyuşmazlığı (`pymysql` Eksikliği):** `backend/requirements.txt` içinde `pymysql` ve `cryptography` yer almıyor (bunlar `database/requirements.txt` içinde). Backend sanal ortamına (`backend/.venv`) her iki `requirements.txt` birlikte kurulmazsa `REPOSITORY_MODE=mysql` modunda `ModuleNotFoundError: No module named 'pymysql'` oluşur.
3. **`ProductService.search()` N+1 Sorgu Darboğazı:** `services/catalog.py` içindeki arama metodu SQL filtrelemesi yapmak yerine `repo.get_products()` ile tüm tabloyu çekip eşleşen **her ürün için ayrı ayrı** `repo.get_product_prices(pid)` çağırıyor. `database/connection.py` havuz (pool) kullanmadığı için 100 ürünlük listede tek arama isteği 101 ayrı MySQL TCP bağlantısı açıp kapatır.
4. **Yeni İlanlarda `old_price: None` TCP Şema Çakışması:** `database.repository.upsert_listing()` veritabanına **ilk kez** eklenen bir ilanda `old_price: None` döndürür. Oysa `backend/schemas.py` içindeki `Event.old_price` alanı `Money` (`gt=0`, `None` kabul etmez) tipindedir. Scraper sadece fiyat değiştiğinde (`old_price is not None and new_price != old_price`) TCP olayı göndermelidir; aksi halde TCP sunucusu `b"invalid\n"` döndürür.
5. **Mimari Uyumsuzluk (Scraper Servis vs. Arka Plan İşçisi):** Backend, Scraper'ı DB'ye yazıp TCP'den olay atan bağımsız bir süreç olarak tasarlamış; ancak Modül 4 (`PriceComparisonService`) Backend'in doğrudan Python içinde çağıracağı bellek-içi bir arama servisi gibi yazılmış.
