import time

from scraper.models.product import Product
from scraper.providers.base_provider import BaseProvider


class DemoProvider(BaseProvider):

    def __init__(self, store, price, delay):

        self.store = store
        self.price = price
        self.delay = delay

    def search(self, keyword: str) -> list[Product]:

        time.sleep(self.delay)

        product = Product(
            name=keyword,
            price=self.price,
            store=self.store,
            currency="TRY"
        )

        return [product]
