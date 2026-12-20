import re
import unicodedata

from decimal import Decimal, InvalidOperation
from scraper.models.product import Product


class DataCleaner:

    STORE_MAPPING = {
        "trendyol.com": "Trendyol",
        "trendyol": "Trendyol",
        "hepsiburada.com": "Hepsiburada",
        "hepsiburada": "Hepsiburada",
        "teknosa": "Teknosa",
        "mediamarkt türkiye": "MediaMarkt",
        "pttavm.com": "PttAVM",
        "pazarama.com": "Pazarama",
        "n11": "n11",
        "apple": "Apple",
        "idefix": "idefix"
    }

    @staticmethod
    def normalize_price(price:str) -> Decimal | None:

        cleaned_price = price.replace("₺", "")
        cleaned_price = cleaned_price.replace("TL", "")
        cleaned_price = cleaned_price.strip()

        if not re.fullmatch(
                r"(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d{1,2})?",
                cleaned_price
        ):
            return None

        cleaned_price = cleaned_price.replace(".", "")
        cleaned_price = cleaned_price.replace(",", ".")

        try:
            value = Decimal(cleaned_price)
            return value if value > 0 else None

        except InvalidOperation:
            return None

    @staticmethod
    def normalize_name(name: str) -> str:

        return " ".join(name.split())

    @classmethod
    def normalize_store(cls, store: str) -> str:

        store = store.strip()

        return cls.STORE_MAPPING.get(
            store.casefold(),
            store
        )

    @staticmethod
    def detect_condition(name: str, store: str) -> str:

        text = f"{name} {store}".casefold()
        text = text.replace("ı", "i")

        text = unicodedata.normalize("NFKD", text)

        text = "".join(
            char for char in text
            if not unicodedata.combining(char)
        )

        refurbished_keywords = [
            "yenilenmis",
            "refurbished",
            "bgrade",
            "a kalite",
            "b kalite",
            "c kalite"
        ]

        used_keywords = [
            "ikinci el",
            "2. el",
            "2.el",
            "second hand",
            "used",
            "kullanilmis"
        ]

        if any(word in text for word in refurbished_keywords):
            return "refurbished"

        if any(word in text for word in used_keywords):
            return "used"

        return "new"


    @staticmethod
    def detect_listing_type(name: str, store: str) -> str:

        text = f"{name} {store}".casefold()

        text = text.replace("ı", "i")

        text = unicodedata.normalize("NFKD", text)

        text = "".join(
            char for char in text
            if not unicodedata.combining(char)
        )

        rental_keywords = [
            "kiralik",
            "kiralama",
            "kiraala",
            "rental"
        ]

        accessory_keywords = [
            "kilif",
            "kapak",
            "sarj cihazi",
            "ekran koruyucu",
            "dolu kasa",
            "phone case",
            "charger",
            "adapter",
            "adaptor",
            "screen protector",
            "koruyucu cam",
            "yedek parca",
            "silikon kilif",
            "laptop cantasi",
            "tasima cantasi",
            "replacement screen"
        ]

        if any(
            word in text
            for word in rental_keywords
        ):
            return "rental"

        if any(
            word in text
            for word in accessory_keywords
        ):
            return "accessory"

        return "product"


    def clean_product(self, product: Product) -> Product:

        product.name = self.normalize_name(product.name)

        product.store = self.normalize_store(product.store)

        product.normalized_price = self.normalize_price(
            product.price
        )

        product.condition = self.detect_condition(
            product.name,
            product.store
        )

        product.listing_type = self.detect_listing_type(
            product.name,
            product.store
        )

        return product

    def clean_products(
            self, products: list[Product]
    ) -> list[Product]:

        cleaned_products = []

        for product in products:

            cleaned_product = self.clean_product(product)

            if cleaned_product.normalized_price is not None:
                cleaned_products.append(cleaned_product)

        return cleaned_products