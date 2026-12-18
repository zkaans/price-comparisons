from scraper.providers.shopping_provider import ShoppingProvider
from scraper.services.data_cleaner import DataCleaner


def main():

    provider = ShoppingProvider()
    cleaner = DataCleaner()

    keyword = input("Enter product name: ")

    products = provider.search(keyword)

    cleaned_products = cleaner.clean_products(products)

    for product in cleaned_products:

        print("Product Name:", product.name)
        print("Original Price:", product.price)
        print("Normalized Price:", product.normalized_price)
        print("Store:", product.store)
        print("Currency:", product.currency)
        print("Condition:", product.condition)
        print("Listing Type:", product.listing_type)

        print("-" * 50)

    print("Original Products:", len(products))
    print("Cleaned Products:", len(cleaned_products))
    print(
        "Removed Products:",
        len(products) - len(cleaned_products)
    )


if __name__ == "__main__":
    main()
