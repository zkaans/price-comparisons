from scraper.providers.shopping_provider import ShoppingProvider

from scraper.services.data_collector import DataCollector
from scraper.services.data_cleaner import DataCleaner
from scraper.services.product_matcher import ProductMatcher
from scraper.services.price_analyzer import PriceAnalyzer


def main():

    providers = [ShoppingProvider()]

    collector = DataCollector(providers)
    cleaner = DataCleaner()
    matcher = ProductMatcher(threshold=0.70)
    analyzer = PriceAnalyzer()

    keyword = input("Enter product name: ")

    products = collector.collect_parallel(keyword)

    cleaned_products = cleaner.clean_products(
        products
    )

    matching_results = matcher.match_products(
        keyword, cleaned_products
    )

    matched_products = [
        item["product"]
        for item in matching_results["matched"]
    ]

    analysis = analyzer.analyze(matched_products)

    print("\n--- MATCHING SUMMARY ---")

    print("Original Products:", len(products))
    print("Matched:", len(matching_results["matched"]))
    print("Rejected:", len(matching_results["rejected"]))
    print("Uncertain:", len(matching_results["uncertain"]))
    print("Separate:", len(matching_results["separate"]))

    if analysis["status"] != "success":

        print("\n", analysis["message"])
        return

    print("\n--- PRICE ANALYSIS ---")

    print("Product:", keyword)
    print("Product Count:", analysis["product_count"])
    print("Store Count:", analysis["store_count"])

    print(
        "Duplicates Removed:",
        analysis["duplicates_removed"]
    )

    print("Minimum Price:", analysis["minimum_price"])
    print("Maximum Price:", analysis["maximum_price"])
    print("Average Price:", analysis["average_price"])
    print("Median Price:", analysis["median_price"])

    print(
        "Price Difference:",
        analysis["price_difference"]
    )

    print(
        f"Savings: {analysis['savings_percentage']}%"
    )

    cheapest = analysis["cheapest_product"]

    print("\n--- CHEAPEST PRODUCT ---")

    print("Product:", cheapest.name)
    print("Store:", cheapest.store)
    print("Price:", cheapest.normalized_price)
    print("URL:", cheapest.url)

    print("\n--- PRICE RANKING ---")

    for rank, product in enumerate(
        analysis["ranked_products"], start=1
    ):

        print(
            f"{rank}. {product.store} - "
            f"{product.normalized_price} TRY"
        )


if __name__ == "__main__":
    main()
