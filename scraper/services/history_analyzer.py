import pandas as pd

from scraper.models.price_record import PriceRecord


class HistoryAnalyzer:

    def __init__(
        self,
        window_size: int = 3,
        trend_threshold: float = 1.0
    ):

        if window_size < 1:
            raise ValueError("Invalid window size")

        if trend_threshold < 0:
            raise ValueError("Invalid trend threshold")

        self.window_size = window_size
        self.trend_threshold = trend_threshold

    @staticmethod
    def prepare_data(
        records: list[PriceRecord]
    ) -> pd.DataFrame:

        data = [
            {
                "recorded_at": record.recorded_at,
                "price": float(record.price)
            }
            for record in records
            if record.price.is_finite()
            and record.price > 0
        ]

        dataframe = pd.DataFrame(
            data,
            columns=["recorded_at", "price"]
        )

        if dataframe.empty:
            return dataframe

        dataframe["recorded_at"] = pd.to_datetime(
            dataframe["recorded_at"]
        )

        dataframe = dataframe.sort_values(
            by="recorded_at"
        )

        dataframe = dataframe.reset_index(drop=True)

        return dataframe

    def detect_trend(
        self, percentage_change: float
    ) -> str:

        if percentage_change > self.trend_threshold:
            return "increasing"

        if percentage_change < -self.trend_threshold:
            return "decreasing"

        return "stable"

    @staticmethod
    def evaluate_price(
        current_price: float,
        average_price: float
    ) -> str:

        difference = (
            (current_price - average_price)
            / average_price
        ) * 100

        if difference < -5:
            return "below_average"

        if difference > 5:
            return "above_average"

        return "near_average"

    def analyze(
        self, records: list[PriceRecord]
    ) -> dict:

        dataframe = self.prepare_data(records)

        if len(dataframe) < 2:

            return {
                "status": "insufficient_data",
                "message": "At least two valid records are required"
            }

        dataframe["moving_average"] = (
            dataframe["price"]
            .rolling(window=self.window_size)
            .mean()
        )

        first_price = float(
            dataframe["price"].iloc[0]
        )

        current_price = float(
            dataframe["price"].iloc[-1]
        )

        historical_minimum = float(
            dataframe["price"].min()
        )

        historical_maximum = float(
            dataframe["price"].max()
        )

        historical_average = float(
            dataframe["price"].mean()
        )

        historical_median = float(
            dataframe["price"].median()
        )

        price_change = current_price - first_price

        percentage_change = (
            price_change / first_price
        ) * 100

        average_difference = (
            (current_price - historical_average)
            / historical_average
        ) * 100

        trend = self.detect_trend(
            percentage_change
        )

        evaluation = self.evaluate_price(
            current_price,
            historical_average
        )

        history = []

        for _, row in dataframe.iterrows():

            moving_average = row["moving_average"]

            history.append({
                "recorded_at": (
                    row["recorded_at"].isoformat()
                ),
                "price": round(
                    float(row["price"]), 2
                ),
                "moving_average": (
                    None if pd.isna(moving_average)
                    else round(float(moving_average), 2)
                )
            })

        return {
            "status": "success",
            "record_count": len(dataframe),
            "first_price": round(first_price, 2),
            "current_price": round(current_price, 2),
            "historical_minimum": round(
                historical_minimum, 2
            ),
            "historical_maximum": round(
                historical_maximum, 2
            ),
            "historical_average": round(
                historical_average, 2
            ),
            "historical_median": round(
                historical_median, 2
            ),
            "price_change": round(price_change, 2),
            "percentage_change": round(
                percentage_change, 2
            ),
            "average_difference": round(
                average_difference, 2
            ),
            "trend": trend,
            "evaluation": evaluation,
            "window_size": self.window_size,
            "history": history
        }
