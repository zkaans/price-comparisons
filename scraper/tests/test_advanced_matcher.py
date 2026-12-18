from scraper.models.product import Product
from scraper.services.data_cleaner import DataCleaner
from scraper.services.advanced_matcher import AdvancedProductMatcher


def main():

    cleaner = DataCleaner()

    matcher = AdvancedProductMatcher(
        threshold=0.70
    )

    test_cases = [

        (
            "iPhone 16 128 GB",
            "Apple iPhone 16 128GB Sifir",
            "matched"
        ),

        (
            "iPhone 16 128 GB",
            "Apple iPhone 16 Pro 128GB Sifir",
            "rejected"
        ),

        (
            "iPhone 16 128 GB",
            "Apple iPhone 16 256GB Sifir",
            "rejected"
        ),

        (
            "Samsung Galaxy S25 256 GB",
            "Samsung Galaxy S25 256GB Sifir",
            "matched"
        ),

        (
            "Samsung Galaxy S25 256 GB",
            "Samsung Galaxy S25 Ultra 256GB Sifir",
            "rejected"
        ),

        (
            "Samsung Galaxy S25 Plus 256 GB",
            "Samsung Galaxy S25+ 256GB Sifir",
            "matched"
        ),

        (
            "RTX 4070 12 GB",
            "ASUS GeForce RTX 4070 12GB Sifir",
            "matched"
        ),

        (
            "RTX 4070 12 GB",
            "MSI RTX 4070 Super 12GB Sifir",
            "rejected"
        ),

        (
            "RTX 4070 12 GB",
            "ASUS RTX 4070 Ti 12GB Sifir",
            "rejected"
        ),

        (
            "RTX 4070 12 GB",
            "RTX 4070 Laptop 8GB Sifir",
            "rejected"
        ),

        (
            "MacBook Air M4",
            "Apple MacBook Pro M4 Sifir",
            "rejected"
        ),

        (
            "MacBook Air M4",
            "Apple MacBook Air M4 Sifir",
            "uncertain"
        ),

        (
            "MacBook Air M4",
            "Apple MacBook Air M3 Sifir",
            "rejected"
        ),

        (
            "PlayStation 5 Slim Digital",
            "Sony PS5 Slim Disc Sifir",
            "rejected"
        ),

        (
            "PlayStation 5 Slim Digital",
            "Sony PS5 Slim Digital Sifir",
            "uncertain"
        ),

        (
            "iPhone 16 128 GB",
            "iPhone 16 128GB Yenilenmiş",
            "separate"
        ),

        (
            "iPhone 16 128 GB",
            "iPhone 16 128GB Kilif",
            "rejected"
        ),

        (
            "MacBook Air M4 16GB RAM 256GB SSD",
            "Apple MacBook Air M4 16GB RAM 256GB SSD Sifir",
            "matched"
        ),

        (
            "MacBook Air M4 16GB RAM 256GB SSD",
            "Apple MacBook Air M4 24GB RAM 256GB SSD Sifir",
            "rejected"
        ),

        (
            "MacBook Air M4 16GB RAM 256GB SSD",
            "Apple MacBook Air M4 16GB RAM 512GB SSD Sifir",
            "rejected"
        ),

        (
            "MacBook Air M4 16GB RAM 256GB SSD",
            "Apple MacBook Air M4 Sifir",
            "uncertain"
        ),

        (
            "MacBook Air M4 16GB RAM 1TB SSD",
            "MacBook Air M4 16GB RAM 1TB SSD Sifir",
            "matched"
        ),

        (
            "PlayStation 5 Slim Digital 1TB",
            "Sony PS5 Slim Digital 1TB Sifir",
            "matched"
        ),

        (
            "PlayStation 5 Slim Digital 1TB",
            "Sony PS5 Slim Disc 1TB Sifir",
            "rejected"
        ),

        (
            "PlayStation 5 Slim Digital 1TB",
            "Sony PS5 Slim Digital 825GB Sifir",
            "rejected"
        ),

        (
            "PlayStation 5 Slim Digital 1TB",
            "Sony PS5 Slim Dijital 1TB Sifir",
            "matched"
        ),

        (
            "PlayStation 5 Slim Digital 1TB",
            "Sony PS5 Slim Digital Sifir",
            "uncertain"
        ),

        (
            "iPhone 16 128GB",
            "iPhone 16 128GB Kilif Sifir",
            "rejected"
        ),

        (
            "Samsung Galaxy S25 256GB",
            "Samsung Galaxy S25 Ekran Koruyucu",
            "rejected"
        ),

        (
            "iPhone 16 128GB",
            "iPhone 16 128GB Kiralik",
            "rejected"
        ),

    ]

    passed = 0

    for index, test in enumerate(
        test_cases, start=1
    ):

        keyword, title, expected = test

        product = Product(
            name=title,
            price="₺50.000,00",
            store="Test Store",
            currency="TRY"
        )

        product = cleaner.clean_product(product)

        actual, score, reason = matcher.evaluate(
            keyword, product
        )

        success = actual == expected

        if success:
            passed += 1

        print(f"\n--- TEST {index} ---")

        print("Query:", keyword)
        print("Product:", title)
        print("Expected:", expected)
        print("Actual:", actual)
        print("Similarity:", round(score * 100, 2), "%")
        print("Reason:", reason)

        print(
            "Result:",
            "PASS" if success else "FAIL"
        )

    total = len(test_cases)

    print("\n--- TEST SUMMARY ---")

    print("Total Tests:", total)
    print("Passed:", passed)
    print("Failed:", total - passed)

    print(
        "Pass Rate:",
        round(passed / total * 100, 2),
        "%"
    )

    assert passed == total, "Some matching tests failed"


if __name__ == "__main__":
    main()
