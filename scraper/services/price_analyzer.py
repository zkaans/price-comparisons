from decimal import Decimal
from statistics import median, mean

from scraper.models.product import Product


class PriceAnalyzer:

    @staticmethod
    def remove_duplicates(
        products: list[Product]
    ) -> list[Product]:

        unique_products = []
        seen = set()

        for product in products:

            key = (
                product.name.casefold(),
                product.store.casefold(),
                product.normalized_price,
                product.currency,
                product.condition,
                product.url
            )

            if key not in seen:

                seen.add(key)
                unique_products.append(product)

        return unique_products

    @staticmethod
    def sort_by_price(
        products: list[Product]
    ) -> list[Product]:

        return sorted(
            products,
            key=lambda product: product.normalized_price
        )

    def analyze(
        self, products: list[Product]
    ) -> dict:

        valid_products = [
            product for product in products
            if product.normalized_price is not None
            and product.normalized_price > 0
            and product.currency == "TRY"
            and product.condition == "new"
            and product.listing_type == "product"
        ]

        unique_products = self.remove_duplicates(
            valid_products
        )

        if not unique_products:
            return {
                "status": "no_results",
                "message": "No matching products found"
            }

        sorted_products = self.sort_by_price(
            unique_products
        )

        prices = [
            product.normalized_price
            for product in sorted_products
        ]

        cheapest_product = sorted_products[0]
        expensive_product = sorted_products[-1]

        minimum_price = min(prices)
        maximum_price = max(prices)

        average_price = mean(prices)
        median_price = median(prices)

        price_difference = (
            maximum_price - minimum_price
        )

        savings_percentage = (
            price_difference / maximum_price
        ) * Decimal("100")

        stores = {
            product.store.casefold()
            for product in sorted_products
        }

        return {
            "status": "success",
            "product_count": len(sorted_products),
            "store_count": len(stores),
            "duplicates_removed": (
                len(valid_products) - len(unique_products)
            ),
            "currency": "TRY",
            "minimum_price": minimum_price,
            "maximum_price": maximum_price,
            "average_price": round(average_price, 2),
            "median_price": round(median_price, 2),
            "price_difference": price_difference,
            "savings_percentage": round(
                savings_percentage, 2
            ),
            "cheapest_product": cheapest_product,
            "expensive_product": expensive_product,
            "ranked_products": sorted_products
        }
