import re

from scraper.models.product import Product
from scraper.services.product_matcher import ProductMatcher


class AdvancedProductMatcher(ProductMatcher):


    @staticmethod
    def normalize_text(text: str) -> str:

        text = text.replace("+", " plus ")

        text = ProductMatcher.normalize_text(text)

        text = re.sub(
            r"\b(?:ps|playstation)\s*([45])\b",
            r"playstation \1",
            text
        )

        text = re.sub(
            r"\b(dijital|disksiz)\b",
            "digital",
            text
        )

        text = re.sub(
            r"\bdiskli\b",
            "disc",
            text
        )

        return " ".join(text.split())


    @staticmethod
    def extract_model(text: str) -> str | None:

        patterns = [
            (
                r"\biphone\s*(\d+)"
                r"(?:\s*(pro\s+max|pro|plus|mini|e|air))?\b"
            ),
            (
                r"\b(?:samsung\s+)?(?:galaxy\s+)?"
                r"(s\d{2}|a\d{2})"
                r"(?:\s*(ultra|plus|fe))?\b"
            ),
            (
                r"\b(?:geforce\s+)?rtx\s*(\d{4})"
                r"(?:\s*(ti\s+super|super|ti))?\b"
            ),
            (
                r"\bmacbook\s+(air|pro)\b"
            ),
            (
                r"\b(?:playstation\s*|ps\s*)([45])"
                r"(?:\s*(pro|slim))?\b"
            )
        ]

        prefixes = [
            "iphone",
            "galaxy",
            "rtx",
            "macbook",
            "playstation"
        ]

        for prefix, pattern in zip(prefixes, patterns):

            match = re.search(pattern, text)

            if match:

                parts = [
                    part for part in match.groups()
                    if part
                ]

                model = prefix + " " + " ".join(parts)

                return model.strip()

        return None

    @staticmethod
    def extract_chip(text: str) -> str | None:

        match = re.search(
            r"\bm[1-9](?:\s+(?:pro|max|ultra))?\b",
            text
        )

        return match.group() if match else None

    @staticmethod
    def extract_edition(text: str) -> str | None:

        if re.search(r"\b(digital|dijital|disksiz)\b", text):
            return "digital"

        if re.search(r"\b(disc|diskli|disk edition)\b", text):
            return "disc"

        return None

    @staticmethod
    def extract_gpu_memory(text: str) -> set[int]:

        matches = re.findall(
            r"\b(\d+)\s*gb\b",
            text
        )

        return {int(value) for value in matches}


    @staticmethod
    def extract_ram(text: str) -> set[int]:

        matches = re.findall(
            r"\b(\d+)\s*gb\s*(?:ram|memory|bellek)\b"
            r"|\b(?:ram|memory|bellek)\s*(\d+)\s*gb\b",
            text
        )

        return {
            int(first or second)
            for first, second in matches
        }

    @staticmethod
    def extract_ssd(text: str) -> set[int]:

        matches = re.findall(
            r"\b(\d+)\s*(gb|tb)\s*(?:ssd|storage|depolama)\b"
            r"|\b(?:ssd|storage|depolama)\s*(\d+)\s*(gb|tb)\b",
            text
        )

        capacities = set()

        for number1, unit1, number2, unit2 in matches:

            number = int(number1 or number2)
            unit = unit1 or unit2

            if unit == "tb":
                number *= 1024

            capacities.add(number)

        return capacities



    def evaluate(
        self, keyword: str, product: Product
    ) -> tuple[str, float, str]:

        query = self.normalize_text(keyword)
        title = self.normalize_text(product.name)

        score = self.calculate_similarity(
            query, title
        )

        if product.listing_type != "product":
            return "rejected", score, "Invalid listing type"

        if product.normalized_price is None:
            return "rejected", score, "Invalid price"

        query_model = self.extract_model(query)
        product_model = self.extract_model(title)

        if query_model is None:
            return "uncertain", score, "Unsupported model"

        if query_model != product_model:
            return "rejected", score, "Different model"

        # PHONE MATCHING
        if query_model.startswith(("iphone", "galaxy")):

            query_storage = self.extract_storage(query)
            product_storage = self.extract_storage(title)

            if len(query_storage) != 1:
                return "uncertain", score, "Specify storage"

            if not product_storage:
                return "uncertain", score, "Unknown storage"

            if len(product_storage) > 1:
                return "uncertain", score, "Multiple capacities"

            if query_storage != product_storage:
                return "rejected", score, "Different storage"

        # GPU MATCHING
        elif query_model.startswith("rtx"):

            laptop_words = (
                r"\b(laptop|notebook|dizustu)\b"
            )

            query_laptop = bool(
                re.search(laptop_words, query)
            )

            product_laptop = bool(
                re.search(laptop_words, title)
            )

            if query_laptop != product_laptop:
                return "rejected", score, "Different GPU type"

            if product_laptop:
                return "uncertain", score, "Laptop specs required"

            query_memory = self.extract_gpu_memory(query)
            product_memory = self.extract_gpu_memory(title)

            if len(query_memory) != 1:
                return "uncertain", score, "Specify GPU memory"

            if not product_memory:
                return "uncertain", score, "Unknown GPU memory"

            if len(product_memory) > 1:
                return "uncertain", score, "Multiple memory values"

            if query_memory != product_memory:
                return "rejected", score, "Different GPU memory"

        # MACBOOK MATCHING
        elif query_model.startswith("macbook"):

            query_chip = self.extract_chip(query)
            product_chip = self.extract_chip(title)

            if not query_chip or not product_chip:
                return "uncertain", score, "Unknown chip"

            if query_chip != product_chip:
                return "rejected", score, "Different chip"

            query_ram = self.extract_ram(query)
            product_ram = self.extract_ram(title)

            query_ssd = self.extract_ssd(query)
            product_ssd = self.extract_ssd(title)

            if len(query_ram) != 1 or len(query_ssd) != 1:
                return "uncertain", score, "Specify RAM and SSD"

            if len(product_ram) != 1 or len(product_ssd) != 1:
                return "uncertain", score, "Unknown or ambiguous specs"

            if query_ram != product_ram:
                return "rejected", score, "Different RAM"

            if query_ssd != product_ssd:
                return "rejected", score, "Different SSD"

        # PLAYSTATION MATCHING
        elif query_model.startswith("playstation"):

            query_edition = self.extract_edition(query)
            product_edition = self.extract_edition(title)

            if not query_edition or not product_edition:
                return "uncertain", score, "Unknown edition"

            if query_edition != product_edition:
                return "rejected", score, "Different edition"

            query_storage = self.extract_storage(query)
            product_storage = self.extract_storage(title)

            if len(query_storage) != 1:
                return "uncertain", score, "Specify console storage"

            if len(product_storage) != 1:
                return "uncertain", score, "Unknown or ambiguous storage"

            if query_storage != product_storage:
                return "rejected", score, "Different storage"

        # SIMILARITY VALIDATION
        if score < self.threshold:
            return "uncertain", score, "Low similarity"

        # CONDITION VALIDATION
        if product.condition in ["used", "refurbished"]:
            return "separate", score, product.condition

        if product.condition != "new":
            return "uncertain", score, "Unknown condition"

        return "matched", score, "Matching product"

