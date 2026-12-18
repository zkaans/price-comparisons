from scraper.providers.shopping_provider import ShoppingProvider


def main():

    provider = ShoppingProvider()

    keyword = input("Enter product name: ")

    products = provider.search(keyword)

    for product in products:
        print("Product Name:", product.name)
        print("Price:", product.price)
        print("Store:", product.store)
        print("Currency:", product.currency)
        print("URL:", product.url)
        print("-" * 40)

    print("Total Products:", len(products))

if __name__ == "__main__":
    main()