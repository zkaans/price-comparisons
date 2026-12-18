from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import as_completed

from scraper.models.product import Product
from scraper.providers.base_provider import BaseProvider


class DataCollector:

    def __init__(
        self,
        providers: list[BaseProvider],
        max_workers: int = 4
    ):

        self.providers = providers
        self.max_workers = max_workers

    def collect_sequential(
        self, keyword: str
    ) -> list[Product]:

        all_products = []

        for provider in self.providers:

            try:
                products = provider.search(keyword)

                all_products.extend(products)

            except Exception as error:

                print(
                    f"{type(provider).__name__} failed: "
                    f"{type(error).__name__}"
                )

        return all_products

    def collect_parallel(
        self, keyword: str
    ) -> list[Product]:

        all_products = []

        with ThreadPoolExecutor(
            max_workers=self.max_workers
        ) as executor:

            futures = {
                executor.submit(
                    provider.search, keyword
                ): provider

                for provider in self.providers
            }

            for future in as_completed(futures):

                provider = futures[future]

                try:
                    products = future.result()

                    all_products.extend(products)

                except Exception as error:

                    print(
                        f"{type(provider).__name__} failed: "
                        f"{type(error).__name__}"
                    )

        return all_products
