# 04 — Veri Toplama ve Fiyat Analizi Modülü (Sinan — Python Scraper)

## 1. Modülün Amacı ve Sorumluluğu
Dış kaynaklardan (SerpApi Google Shopping API ve eğitim amaçlı Books to Scrape HTML sayfası) çok iş parçacıklı (`ThreadPoolExecutor`) olarak ürün ilanlarını toplar, Türkçe fiyat/metin temizliği yapar, kural + bulanık benzerlik (fuzzy similarity) tabanlı ürün eşleştirmesi uygular ve güncel/geçmiş fiyat istatistiklerini hesaplar. Tüm bu hattı `PriceComparisonService` sınıfı altında JSON uyumlu tek bir Python arayüzü olarak dışarı açar.

---

## 2. Dosya ve Kod Akışı
- **`scraper/models/` (`product.py`, `price_record.py`):** Ham ve temizlenmiş ilan verisini taşıyan `Product` dataclass'ı ile tarihsel fiyat noktasını taşıyan `PriceRecord` dataclass'ı.
- **`scraper/providers/` (`base_provider.py`, `shopping_provider.py`, `scraping_provider.py`, `demo_provider.py`):** Soyut `BaseProvider.search(keyword) -> list[Product]` arayüzü. `ShoppingProvider` SerpApi (`google_shopping`, `gl=tr`) üzerinden JSON veri çeker; `ScrapingProvider` `requests` + `BeautifulSoup` ile `books.toscrape.com` HTML'ini ayrıştırır; `DemoProvider` eşzamanlılık testi için yapay gecikme üretir.
- **`scraper/services/data_collector.py`:** `DataCollector`, verilen provider listesini sıralı (`collect_sequential`) veya `ThreadPoolExecutor(max_workers=4)` ile paralel (`collect_parallel`) çalıştırıp sonuçları birleştirir.
- **`scraper/services/data_cleaner.py`:** `DataCleaner`, mağaza isimlerini eşler (`STORE_MAPPING`), Türkçe fiyatları `Decimal`'a çevirir (`normalize_price`), NFKD normalizasyonuyla ürün durumunu (`new`, `used`, `refurbished`; varsayılan `new`) ve ilan tipini (`product`, `accessory`, `rental`) tespit eder.
- **`scraper/services/query_builder.py`:** `build_search_query(product)` veritabanındaki `products.specs` JSON alanından (`ram`, `ssd`/`storage`, `edition`) arama sorgusu üretir.
- **`scraper/run_sync.py`:** Veritabanı ve Backend TCP entegrasyon köprüsü (`--apply`, `--product-id`). Kayıtlı mağazaları okur, eşleşen ilanları `upsert_listing` ile yazar, fiyat değiştiyse `127.0.0.1:9000` TCP portuna `price_updated` olayı yollar.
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
- **MySQL ve Backend TCP entegrasyonu tamamlandı (`scraper/run_sync.py`).**
  - `database.repository.get_products()` ile katalog ürünlerini okur, `build_search_query()` ile `specs` bilgisini sorguya ekler (`Galaxy Tab` desteklenmediği için atlanır).
  - `stores` tablosundaki kayıtlı mağazalarla eşleşen ilanları `database.repository.upsert_listing(...)` ile yazar (`external_id = sha256(f"{product_id}|{url}")`).
  - Fiyat değiştiyse (`old_price is not None and old_price != new_price`), `TCP_SHARED_SECRET` ile `127.0.0.1:9000` portuna `\n` sonlandırmalı `price_updated` JSON olayı yollar (`busy` yanıtında 3 deneme, 8192 byte sınırı).
  - Önizleme: `python -m scraper.run_sync` | DB'ye yazma: `python -m scraper.run_sync --apply` | Tek ürün: `python -m scraper.run_sync --product-id 2 --apply`.

### Olması Gereken Bağlantı
- Mevcut `run_sync.py` akışı Database ve Backend ile doğrudan uyumludur. İsteğe bağlı olarak zamanlanmış çalışma (cron / task scheduler) ve kayıtlı olmayan yeni mağazalar için `database.repository.get_or_create_store()` kullanımı eklenebilir.

---

## 5. Entegrasyon Riskleri / Uyuşmazlıklar
1. **Kayıtlı Olmayan Mağazalar Atlanıyor:** `run_sync.py` yalnızca MySQL `stores` tablosunda zaten bulunan mağazaları (`SELECT id, name FROM stores`) kaydeder; yeni mağazalar `Skipped Store` olarak atlanır (`database.repository.get_or_create_store()` çağrılmıyor).
2. **`ScrapingProvider` (`Books to Scrape`) ile `DataCleaner` Fiyat Formatı Çakışması:** `ScrapingProvider` fiyatları `"£51.77"` (`GBP`, nokta ondalık ayraçlı) olarak çekiyor; fakat `DataCleaner.normalize_price()` sadece `₺`/`TL` temizliyor ve yalnızca Türkçe binlik-nokta/ondalık-virgül regex'ini kabul ediyor (`data_cleaner.py:27-35`). Bu yüzden `clean_products()`, `ScrapingProvider`'dan gelen ürünlerin tamamını `None` sayıp siliyor.
3. **Desteklenmeyen Model Aileleri:** `AdvancedProductMatcher` yalnızca 5 ürün ailesini (iPhone, Galaxy S/A, RTX, MacBook Air/Pro, PlayStation 4/5) destekler. `Galaxy Tab` gibi katalog ürünleri `run_sync.py` içinde atlanır, diğer modeller `uncertain` grubuna düşer.
4. **`Decimal -> float` Serileştirme Kaybı ve Mimari Tekrar:** `PriceComparisonService.serialize()` tüm `Decimal` fiyatları `float`'a dönüştürüyor; `run_sync.py` bunu `Decimal(str(...))` ile geri çevirir. Ayrıca `PriceAnalyzer` ve `HistoryAnalyzer` (`pandas` bağımlılığı, `analyze_history()` içinde lazy-load), Backend'deki `algorithms/prices.py` ve `/products/{id}/history` ile kısmen aynı işi tekrar ediyor.
