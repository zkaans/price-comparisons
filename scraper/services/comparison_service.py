from dataclasses import asdict, is_dataclass
from decimal import Decimal
from datetime import datetime

from scraper.providers.shopping_provider import ShoppingProvider

from scraper.models.price_record import PriceRecord

from scraper.services.data_collector import DataCollector
from scraper.services.data_cleaner import DataCleaner
from scraper.services.advanced_matcher import AdvancedProductMatcher
from scraper.services.price_analyzer import PriceAnalyzer


class PriceComparisonService:

    def __init__(self):

        self.collector = DataCollector(
            providers=[ShoppingProvider()]
        )

        self.cleaner = DataCleaner()

        self.matcher = AdvancedProductMatcher(
            threshold=0.70
        )

        self.price_analyzer = PriceAnalyzer()
        self._history_analyzer = None

    @staticmethod
    def serialize(value):

        if is_dataclass(value):
            return PriceComparisonService.serialize(
                asdict(value)
            )

        if isinstance(value, Decimal):
            return float(value)

        if isinstance(value, datetime):
            return value.isoformat()

        if isinstance(value, dict):
            return {
                key: PriceComparisonService.serialize(item)
                for key, item in value.items()
            }

        if isinstance(value, (list, tuple)):
            return [
                PriceComparisonService.serialize(item)
                for item in value
            ]

        return value

    def search(self, keyword: str) -> dict:

        keyword = keyword.strip()

        if not keyword:

            return {
                "status": "invalid_query",
                "message": "Product name cannot be empty"
            }

        products = self.collector.collect_parallel(
            keyword
        )

        cleaned_products = self.cleaner.clean_products(
            products
        )

        matching_results = self.matcher.match_products(
            keyword,
            cleaned_products
        )

        matched_products = [
            item["product"]
            for item in matching_results["matched"]
        ]

        price_analysis = self.price_analyzer.analyze(
            matched_products
        )

        if not products:
            status = "no_data"
        elif price_analysis["status"] == "success":
            status = "success"
        else:
            status = "no_matches"

        result = {
            "status": status,
            "query": keyword,
            "currency": "TRY",
            "summary": {
                "total_products": len(products),
                "cleaned_products": len(cleaned_products),
                "matched": len(matching_results["matched"]),
                "rejected": len(matching_results["rejected"]),
                "uncertain": len(matching_results["uncertain"]),
                "separate": len(matching_results["separate"])
            },
            "price_analysis": price_analysis,
            "matching_results": matching_results
        }

        return self.serialize(result)

    def analyze_history(self, records: list[dict]) -> dict:

        price_records = []

        for record in records:

            recorded_at = record["recorded_at"]

            if isinstance(recorded_at, str):
                recorded_at = datetime.fromisoformat(
                    recorded_at
                )

            price_record = PriceRecord(
                recorded_at=recorded_at,
                price=Decimal(str(record["price"]))
            )

            price_records.append(price_record)

        if self._history_analyzer is None:
            from scraper.services.history_analyzer import HistoryAnalyzer

            self._history_analyzer = HistoryAnalyzer(
                window_size=3,
                trend_threshold=1.0
            )

        result = self._history_analyzer.analyze(
            price_records
        )

        return self.serialize(result)
