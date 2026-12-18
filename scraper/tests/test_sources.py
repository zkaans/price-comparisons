
from scraper.providers.scraping_provider import ScrapingProvider
from scraper.providers.shopping_provider import ShoppingProvider
from scraper.services.data_collector import DataCollector


def main():

    providers = [
        ScrapingProvider(),
        ShoppingProvider()
    ]

    collector = DataCollector(
        providers,
        max_workers=2
    )

    keyword = input("Enter product name: ")

    products = collector.collect_parallel(keyword)

    print("\n--- MULTI-SOURCE COLLECTION ---")

    for product in products:

        print("Name:", product.name)
        print("Price:", product.price)
        print("Store:", product.store)
        print("Currency:", product.currency)
        print("-" * 40)

    print("Total Products:", len(products))

    scraped_count = sum(
        product.store == "Books to Scrape"
        for product in products
    )

    print("Scraped Products:", scraped_count)

    print(
        "API Products:",
        len(products) - scraped_count
    )


if __name__ == "__main__":
    main()
