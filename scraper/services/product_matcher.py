import re
import unicodedata

from difflib import SequenceMatcher
from scraper.models.product import Product


class ProductMatcher:

    def __init__(self, threshold: float = 0.70):

        self.threshold = threshold

    @staticmethod
    def normalize_text(text: str) -> str:

        text = text.casefold().replace("ı", "i")

        text = unicodedata.normalize("NFKD", text)

        text = "".join(
            char for char in text
            if not unicodedata.combining(char)
        )

        text = re.sub(r"[^a-z0-9\s]", " ", text)

        text = re.sub(
            r"(\d+)\s*(gb|tb)\b",
            r"\1 \2",
            text
        )

        return " ".join(text.split())

    @staticmethod
    def extract_model(text: str) -> str | None:

        pattern = (
            r"\biphone\s*(\d+)"
            r"(?:\s+(pro\s+max|pro|plus|mini|e|air))?\b"
        )

        match = re.search(pattern, text)

        if match:

            model_number = match.group(1)
            variant = match.group(2) or ""

            return f"iphone {model_number} {variant}".strip()

        return None

    @staticmethod
    def extract_storage(text: str) -> set[int]:

        matches = re.findall(
            r"\b(\d+)\s*(gb|tb)\b",
            text
        )

        capacities = set()

        for number, unit in matches:

            value = int(number)

            if unit == "tb":
                value *= 1024

            if value >= 32:
                capacities.add(value)

        return capacities

    def calculate_similarity(
        self, keyword: str, product_name: str
    ) -> float:

        keyword = self.normalize_text(keyword)
        product_name = self.normalize_text(product_name)

        keyword_words = set(keyword.split())
        product_words = set(product_name.split())

        if not keyword_words:
            return 0.0

        token_score = len(
            keyword_words & product_words
        ) / len(keyword_words)

        sequence_score = SequenceMatcher(
            None, keyword, product_name
        ).ratio()

        return round(
            0.70 * token_score +
            0.30 * sequence_score,
            4
        )

    def evaluate(
        self, keyword: str, product: Product
    ) -> tuple[str, float, str]:

        query = self.normalize_text(keyword)
        title = self.normalize_text(product.name)

        score = self.calculate_similarity(
            keyword, product.name
        )

        if product.listing_type != "product":
            return "rejected", score, "Invalid listing type"

        if product.normalized_price is None:
            return "rejected", score, "Invalid price"

        query_model = self.extract_model(query)
        product_model = self.extract_model(title)

        if query_model is None:
            return "uncertain", score, "Unsupported model"

        if product_model != query_model:
            return "rejected", score, "Different model"

        query_storage = self.extract_storage(query)
        product_storage = self.extract_storage(title)

        if query_storage:

            if not product_storage:
                return "uncertain", score, "Unknown storage"

            if not query_storage.issubset(product_storage):
                return "rejected", score, "Different storage"

            if len(product_storage) > 1:
                return "uncertain", score, "Multiple capacities"

        if score < self.threshold:
            return "uncertain", score, "Low similarity"

        if product.condition in ["used", "refurbished"]:
            return "separate", score, product.condition

        if product.condition == "unknown":
            return "uncertain", score, "Unknown condition"

        return "matched", score, "Matching product"

    def match_products(
        self, keyword: str, products: list[Product]
    ) -> dict:

        results = {
            "matched": [],
            "rejected": [],
            "uncertain": [],
            "separate": []
        }

        for product in products:

            status, score, reason = self.evaluate(
                keyword, product
            )

            results[status].append({
                "product": product,
                "score": score,
                "reason": reason
            })

        return results
