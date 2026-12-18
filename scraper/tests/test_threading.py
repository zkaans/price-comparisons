import time

from scraper.providers.demo_provider import DemoProvider
from scraper.services.data_collector import DataCollector
from scraper.services.data_cleaner import DataCleaner


def main():

    providers = [
        DemoProvider(
            "Demo Store A", "₺65.000,00", 3
        ),
        DemoProvider(
            "Demo Store B", "₺62.000,00", 4
        ),
        DemoProvider(
            "Demo Store C", "₺67.500,00", 2
        )
    ]

    collector = DataCollector(
        providers, max_workers=3
    )

    cleaner = DataCleaner()

    keyword = input("Enter product name: ")

    print("\nStarting sequential collection...")

    start = time.perf_counter()

    sequential_products = collector.collect_sequential(
        keyword
    )

    sequential_time = time.perf_counter() - start

    print("\nStarting parallel collection...")

    start = time.perf_counter()

    parallel_products = collector.collect_parallel(
        keyword
    )

    parallel_time = time.perf_counter() - start

    cleaned_products = cleaner.clean_products(
        parallel_products
    )

    print("\n--- PRODUCT RESULTS ---")

    for product in cleaned_products:

        print("Product:", product.name)
        print("Price:", product.normalized_price)
        print("Store:", product.store)
        print("-" * 40)

    print("\n--- PERFORMANCE RESULTS ---")

    print(
        "Sequential Products:",
        len(sequential_products)
    )

    print(
        "Parallel Products:",
        len(parallel_products)
    )

    print(
        f"Sequential Time: {sequential_time:.2f} seconds"
    )

    print(
        f"Parallel Time: {parallel_time:.2f} seconds"
    )

    speedup = sequential_time / parallel_time

    improvement = (
        (sequential_time - parallel_time)
        / sequential_time
    ) * 100

    print(f"Speedup: {speedup:.2f}x")

    print(
        f"Time Reduction: {improvement:.2f}%"
    )


if __name__ == "__main__":
    main()
