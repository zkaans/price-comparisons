from datetime import datetime
from decimal import Decimal

from scraper.models.price_record import PriceRecord
from scraper.services.history_analyzer import HistoryAnalyzer


def main():

    records = [
        PriceRecord(
            datetime(2026, 12, 10),
            Decimal("75000.00")
        ),
        PriceRecord(
            datetime(2026, 12, 11),
            Decimal("73000.00")
        ),
        PriceRecord(
            datetime(2026, 12, 12),
            Decimal("74500.00")
        ),
        PriceRecord(
            datetime(2026, 12, 13),
            Decimal("70000.00")
        ),
        PriceRecord(
            datetime(2026, 12, 14),
            Decimal("71000.00")
        ),
        PriceRecord(
            datetime(2026, 12, 15),
            Decimal("68000.00")
        ),
        PriceRecord(
            datetime(2026, 12, 16),
            Decimal("65000.00")
        )
    ]

    analyzer = HistoryAnalyzer(
        window_size=3,
        trend_threshold=1.0
    )

    result = analyzer.analyze(records)

    if result["status"] != "success":

        print(result["message"])
        return

    print("--- HISTORICAL PRICE ANALYSIS ---")

    print("Product: iPhone 16 128 GB")
    print("Data Source: Simulated Test Data")
    print("Record Count:", result["record_count"])
    print("First Price:", result["first_price"])
    print("Current Price:", result["current_price"])

    print(
        "Historical Minimum:",
        result["historical_minimum"]
    )

    print(
        "Historical Maximum:",
        result["historical_maximum"]
    )

    print(
        "Historical Average:",
        result["historical_average"]
    )

    print(
        "Historical Median:",
        result["historical_median"]
    )

    print("Price Change:", result["price_change"])

    print(
        f"Percentage Change: "
        f"{result['percentage_change']}%"
    )

    print(
        f"Difference From Average: "
        f"{result['average_difference']}%"
    )

    print("Trend:", result["trend"])
    print("Evaluation:", result["evaluation"])

    print("\n--- MOVING AVERAGE ---")

    for record in result["history"]:

        date = record["recorded_at"][:10]

        print(
            f"Date: {date} | "
            f"Price: {record['price']} | "
            f"Moving Average: "
            f"{record['moving_average']}"
        )

    print("\n--- EMPTY DATA TEST ---")

    empty_result = analyzer.analyze([])

    print("Status:", empty_result["status"])
    print("Message:", empty_result["message"])


if __name__ == "__main__":
    main()
