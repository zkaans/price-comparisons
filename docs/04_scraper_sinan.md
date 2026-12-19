# 04 — Veri Toplama ve Fiyat Analizi Modülü (Sinan — Python Scraper)

## 1. Modülün Amacı ve Sorumluluğu
Dış kaynaklardan (SerpApi Google Shopping API ve eğitim amaçlı Books to Scrape HTML sayfası) çok iş parçacıklı (`ThreadPoolExecutor`) olarak ürün ilanlarını toplar, Türkçe fiyat/metin temizliği yapar, kural + bulanık benzerlik (fuzzy similarity) tabanlı ürün eşleştirmesi uygular ve güncel/geçmiş fiyat istatistiklerini hesaplar. Tüm bu hattı `PriceComparisonService` sınıfı altında JSON uyumlu tek bir Python arayüzü olarak dışarı açar.

---

## 2. Dosya ve Kod Akışı
- **`scraper/models/` (`product.py`, `price_record.py`):** Ham ve temizlenmiş ilan verisini taşıyan `Product` dataclass'ı ile tarihsel fiyat noktasını taşıyan `PriceRecord` dataclass'ı.
- **`scraper/providers/` (`base_provider.py`, `shopping_provider.py`, `scraping_provider.py`, `demo_provider.py`):** Soyut `BaseProvider.search(keyword) -> list[Product]` arayüzü. `ShoppingProvider` SerpApi (`google_shopping`, `gl=tr`) üzerinden JSON veri çeker; `ScrapingProvider` `requests` + `BeautifulSoup` ile `books.toscrape.com` HTML'ini ayrıştırır; `DemoProvider` eşzamanlılık testi için yapay gecikme üretir.
- **`scraper/services/data_collector.py`:** `DataCollector`, verilen provider listesini sıralı (`collect_sequential`) veya `ThreadPoolExecutor(max_workers=4)` ile paralel (`collect_parallel`) çalıştırıp sonuçları birleştirir.
- **`scraper/services/data_cleaner.py`:** `DataCleaner`, mağaza isimlerini eşler (`STORE_MAPPING`), Türkçe fiyatları `Decimal`'a çevirir (`normalize_price`), başlık metninden ürün durumunu (`new`, `used`, `refurbished`, `unknown`) ve ilan tipini (`product`, `accessory`, `rental`) tespit eder.
- **`scraper/services/product_matcher.py` & `advanced_matcher.py`:** `AdvancedProductMatcher`, `0.70 * token_score + 0.30 * SequenceMatcher` benzerlik skorunu regex tabanlı donanım doğrulamasıyla (iPhone/Galaxy depolama, RTX VRAM, MacBook çip+RAM+SSD, PlayStation sürüm+depolama) birleştirerek ilanları `matched`, `rejected`, `uncertain`, `separate` olarak 4 gruba ayırır.
- **`scraper/services/price_analyzer.py` & `history_analyzer.py`:** `PriceAnalyzer` mükerrer ilanları silip min/max/ortalama/medyan fiyat ve tasarruf yüzdesini hesaplar; `HistoryAnalyzer` `pandas` ile hareketli ortalama (`rolling mean`) ve fiyat trendini (`increasing`, `decreasing`, `stable`) çıkarır.
- **`scraper/services/comparison_service.py`:** Tüm boru hattını birleştiren ana cephe (`PriceComparisonService`).

**Çalışma Sırası:**
1. `PriceComparisonService.search(keyword)` -> `DataCollector.collect_parallel()` (SerpApi çağrısı).
2. `DataCleaner.clean_products()` -> fiyatı geçersiz olanları eler, `normalized_price`, `condition`, `listing_type` doldurur.
3. `AdvancedProductMatcher.match_products()` -> yalnızca `matched` grubundaki ürünleri `PriceAnalyzer.analyze()` metoduna gönderir -> `serialize()` ile tüm çıktı JSON uyumlu `dict`'e çevrilir.

---

## 3. Girdi / Çıktı (I/O) ve Veri Yapıları
- **Girdi:** `scraper/.env` içindeki `SERPAPI_KEY`, `search(keyword: str)` için arama metni (örn. `"iPhone 16 128 GB"`), `analyze_history(records: list[dict])` için `[{"recorded_at": "2026-12-14", "price": 71000}, ...]` listesi.
- **Çıktı:** `Decimal` değerleri `float`'a, `datetime` değerleri ISO-8601 `str`'ye dönüştürülmüş iç içe Python `dict` yapısı.

```python
# scraper/models/product.py — Dahili ilan modeli
@dataclass
class Product:
    name: str
    price: str
    store: str
    currency: str = "TRY"
    url: str = ""
    image: str = ""
    normalized_price: Decimal | None = None
    condition: str = "unknown"       # "new" | "used" | "refurbished" | "unknown"
    listing_type: str = "unknown"    # "product" | "accessory" | "rental" | "unknown"

# PriceComparisonService.search(keyword) dönüş şeması (özet)
{
    "status": "success" | "no_matches" | "no_data" | "invalid_query",
    "query": "iPhone 16 128 GB",
    "currency": "TRY",
    "summary": {"total_products": 40, "cleaned_products": 38, "matched": 3, "rejected": 15, "uncertain": 17, "separate": 3},
    "price_analysis": {"minimum_price": 65000.0, "maximum_price": 79000.0, "ranked_products": [...]},
    "matching_results": {"matched": [...], "rejected": [...], "uncertain": [...], "separate": [...]}
}
```

---

## 4. Diğer Modüllerle Entegrasyon (Mevcut vs. Olması Gereken)

### Mevcut Durum
- **Tamamen bağımsız (standalone).** Kod içinde `database` veya `backend` modüllerine ait hiçbir import, DB yazma çağrısı veya TCP `9000` soket bildirimi bulunmuyor.

### Olması Gereken Bağlantı
Scraper için diğer modüllerin tasarımına uygun **senkronizasyon scripti (`scraper/sync_runner.py`)** eklenmeli:
1. **Modül 3'ten (Database) aktif ürünleri okumalı:** `database.repository.get_products()` ile katalogdaki ürünleri alıp her biri için arama sorgusu üretmeli.
2. **Modül 3'e (Database) eşleşen ilanları yazmalı:** Eşleşen her ilanı `database.repository.upsert_listing(...)` ile MySQL'e kaydetmeli.
3. **Modül 2'ye (Backend) TCP fiyat olayı göndermeli:** `upsert_listing` sonucunda fiyat değişmişse (`old_price is not None and new_price != old_price`) `127.0.0.1:9000` TCP soketine `price_updated` JSON satırı yollamalıdır:

```python
# scraper -> database + backend olması gereken entegrasyon köprüsü
import json, socket, uuid
from datetime import datetime, timezone
from decimal import Decimal
from database.repository import get_products, upsert_listing

for prod in get_products():
    report = service.search(f"{prod['name']} {prod['specs'].get('storage', '')}".strip())
    for item in report.get("matching_results", {}).get("matched", []):
        p = item["product"]
        saved = upsert_listing(
            store_id=resolve_store_id(p["store"]),
            external_id=make_external_id(p["store"], p["url"]),
            url=p["url"],
            current_price=Decimal(str(p["normalized_price"])),
            in_stock=True,
            product_id=prod["id"],
        )
        if saved["old_price"] is not None and saved["new_price"] != saved["old_price"]:
            frame = {
                "secret": TCP_SHARED_SECRET,
                "event_id": str(uuid.uuid4()),
                "event": "price_updated",
                "product_id": saved["product_id"],
                "listing_id": saved["listing_id"],
                "store_id": saved["store_id"],
                "old_price": f"{saved['old_price']:.2f}",
                "new_price": f"{saved['new_price']:.2f}",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            with socket.create_connection(("127.0.0.1", 9000), timeout=4) as sock:
                sock.sendall((json.dumps(frame) + "\n").encode("utf-8"))
```

---

## 5. Entegrasyon Riskleri / Uyuşmazlıklar
1. **Kritik Mantık Kısıtı — `condition == "new"` Kuralı Normal İlanları Eliyor:** `DataCleaner.detect_condition()` (`data_cleaner.py:90-93`) yalnızca ürün başlığında açıkça `"sıfır"`, `"sifir"` veya `"brand new"` kelimesi geçiyorsa `"new"`, geçmiyorsa `"unknown"` döndürüyor. Hem `AdvancedProductMatcher.evaluate()` (`advanced_matcher.py:302`) hem `PriceAnalyzer.analyze()` (`price_analyzer.py:54`) `condition != "new"` olan ilanları elediği için, başlığında "sıfır" yazmayan gerçek mağaza ilanlarının büyük kısmı `"uncertain"` grubuna düşüp fiyat analizine giremiyor.
2. **`ScrapingProvider` (`Books to Scrape`) ile `DataCleaner` Fiyat Formatı Çakışması:** `ScrapingProvider` fiyatları `"£51.77"` (`GBP`, nokta ondalık ayraçlı) olarak çekiyor; fakat `DataCleaner.normalize_price()` sadece `₺`/`TL` temizliyor ve yalnızca Türkçe binlik-nokta/ondalık-virgül regex'ini kabul ediyor (`data_cleaner.py:27-35`). Bu yüzden `clean_products()`, `ScrapingProvider`'dan gelen ürünlerin tamamını `None` sayıp siliyor.
3. **Veri Modelinde DB Anahtarlarının Eksik Olması (`store_id`, `external_id`):** `scraper/models/product.py` içinde mağaza tekil ID'si (`store_id`) ve mağaza ürün kodu (`external_id`) yok. DB'de `UNIQUE(store_id, external_id)` zorunlu olduğu için URL'den deterministik bir `external_id` (örn. URL SHA-256 özeti) üreten ve mağaza adını `stores` tablosundaki `id` ile eşleyen bir adaptör şarttır.
4. **Katalog Ürün Adlarıyla `AdvancedProductMatcher` Kural Çatışması:** DB `seed.py` ve Frontend'deki ürün adları `"iPhone 17"`, `"MacBook Air M4"`, `"PlayStation 5"`, `"Samsung Galaxy Tab S10"` şeklindedir. `AdvancedProductMatcher` ise arama sorgusunda kapasite/RAM/SSD/sürüm yazmıyorsa (`"Specify storage"`, `"Specify RAM and SSD"`, `"Unknown edition"`) veya model ailesi tanımlı değilse (`Galaxy Tab` regex'te yok -> `"Unsupported model"`) eşleşmeyi reddedip `"uncertain"` döndürür. Sorgu üretilirken `products.specs` JSON alanındaki donanım bilgileri sorguya eklenmelidir.
5. **`Decimal -> float` Serileştirme Kaybı ve Mimari Tekrar:** `PriceComparisonService.serialize()` tüm `Decimal` fiyatları `float`'a dönüştürüyor; Backend (`Money`) ve Database (`DECIMAL(14,2)`) ise kuruş hassasiyeti için `float` yerine `Decimal` / `"45000.00"` string bekliyor. Ayrıca `PriceAnalyzer` ve `HistoryAnalyzer` (`pandas` bağımlılığı), Backend'deki `algorithms/prices.py` ve `/products/{id}/history` ile kısmen aynı işi tekrar ediyor.
