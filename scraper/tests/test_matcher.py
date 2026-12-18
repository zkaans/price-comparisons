from scraper.providers.shopping_provider import ShoppingProvider
from scraper.services.data_cleaner import DataCleaner
from scraper.services.data_collector import DataCollector
from scraper.services.product_matcher import ProductMatcher


def main():

    providers = [
        ShoppingProvider()
    ]

    collector = DataCollector(providers)
    cleaner = DataCleaner()
    matcher = ProductMatcher(threshold=0.70)

    keyword = input("Enter product name: ")

    products = collector.collect_parallel(keyword)

    cleaned_products = cleaner.clean_products(
        products
    )

    results = matcher.match_products(
        keyword, cleaned_products
    )

    for status, items in results.items():

        print(f"\n--- {status.upper()} PRODUCTS ---")

        for item in items:

            product = item["product"]

            print("Product:", product.name)
            print("Price:", product.normalized_price)
            print("Store:", product.store)
            print("Condition:", product.condition)

            print(
                f"Similarity: {item['score'] * 100:.2f}%"
            )

            print("Reason:", item["reason"])
            print("-" * 50)

    print("\n--- MATCHING SUMMARY ---")

    print("Original Products:", len(products))
    print("Cleaned Products:", len(cleaned_products))

    print("Matched:", len(results["matched"]))
    print("Rejected:", len(results["rejected"]))
    print("Uncertain:", len(results["uncertain"]))
    print("Separate:", len(results["separate"]))


if __name__ == "__main__":
    main()
