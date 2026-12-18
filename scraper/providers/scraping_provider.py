import requests

from bs4 import BeautifulSoup
from urllib.parse import urljoin

from scraper.models.product import Product
from scraper.providers.base_provider import BaseProvider


class ScrapingProvider(BaseProvider):

    def __init__(self):

        self.url = "https://books.toscrape.com/"

    def search(self, keyword: str) -> list[Product]:

        response = requests.get(
            self.url,
            timeout=10
        )

        response.raise_for_status()
        response.encoding = "utf-8"

        soup = BeautifulSoup(
            response.text,
            "html.parser"
        )

        items = soup.select("article.product_pod")

        products = []

        for item in items:

            name = item.h3.a["title"]

            if keyword.casefold() not in name.casefold():
                continue

            price = item.select_one(
                "p.price_color"
            ).get_text(strip=True)

            product_url = urljoin(
                self.url,
                item.h3.a["href"]
            )

            image_url = urljoin(
                self.url,
                item.img["src"]
            )

            product = Product(
                name=name,
                price=price,
                store="Books to Scrape",
                currency="GBP",
                url=product_url,
                image=image_url
            )

            products.append(product)

        return products
