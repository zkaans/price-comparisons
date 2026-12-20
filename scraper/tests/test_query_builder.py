from scraper.services.query_builder import build_search_query


def main():

    products = [
        {
            "name": "iPhone 17",
            "specs": {
                "ram": "8GB",
                "storage": "128GB"
            }
        },
        {
            "name": "Samsung Galaxy S25",
            "specs": {
                "ram": "8GB",
                "storage": "256GB"
            }
        },
        {
            "name": "MacBook Air M4",
            "specs": {
                "ram": "16GB",
                "ssd": "256GB"
            }
        },
        {
            "name": "PlayStation 5",
            "specs": {
                "storage": "1TB"
            }
        }
    ]

    for product in products:

        query = build_search_query(product)

        print("Original Name:", product["name"])
        print("Search Query:", query)
        print("-" * 50)


if __name__ == "__main__":
    main()