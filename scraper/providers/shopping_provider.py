import os
import requests

from dotenv import load_dotenv
from scraper.models.product import Product
from scraper.providers.base_provider import BaseProvider

class ShoppingProvider(BaseProvider):
    def __init__(self):
        load_dotenv()

        self.api_key = os.getenv("SERPAPI_KEY")
        self.url = "https://serpapi.com/search.json"

        if not self.api_key:
            raise ValueError("API key not found")

    def search(self, keyword: str) -> list[Product]:

        params = {
            "engine" : "google_shopping",
            "q": keyword,
            "gl": "tr",
            "hl": "tr",
            "api_key": self.api_key,
        }

        response = requests.get(self.url, params=params, timeout=30)
        response.raise_for_status()

        data = response.json()

        if "error" in data:
            raise RuntimeError(data["error"])

        products = []

        for item in data.get("shopping_results", []):

            product = Product(
                name = item.get("title", ""),
                price = item.get("price", ""),
                store = item.get("source", "Unknown"),
                currency = "TRY",
                url = item.get("link") or item.get("product_link") or "",
                image = item.get("thumbnail", "")
            )

            products.append(product)

        return products