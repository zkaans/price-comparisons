import json

from scraper.services.comparison_service import PriceComparisonService


def main():

    service = PriceComparisonService()

    keyword = input("Enter product name: ")

    result = service.search(keyword)

    print("\n--- SERVICE RESPONSE ---")

    print(
        json.dumps(
            result,
            indent=4,
            ensure_ascii=False,
            allow_nan=False
        )
    )

    print("\n--- EMPTY QUERY TEST ---")

    empty_result = service.search("")

    print(empty_result)

    assert empty_result["status"] == "invalid_query"

    print("\n--- HISTORY SERVICE TEST ---")

    records = [
        {
            "recorded_at": "2026-12-14",
            "price": 71000
        },
        {
            "recorded_at": "2026-12-15",
            "price": 68000
        },
        {
            "recorded_at": "2026-12-16",
            "price": 65000
        }
    ]

    history_result = service.analyze_history(
        records
    )

    print(
        json.dumps(
            history_result,
            indent=4,
            ensure_ascii=False,
            allow_nan=False
        )
    )

    assert history_result["status"] == "success"
    assert history_result["trend"] == "decreasing"

    print("\n--- ALL SERVICE CHECKS COMPLETED ---")


if __name__ == "__main__":
    main()
