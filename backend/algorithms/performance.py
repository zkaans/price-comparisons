"""Benchmark ranking only. Both algorithms consume identical normalized input."""

from random import Random
from statistics import median
from timeit import repeat

from .prices import key, normalize, top_k


def sort_k(rows, k):
    return sorted((row for row in rows if row["available"]), key=key)[:k]


def benchmark():
    rng = Random(42)
    print("n,k,sort_ms,heap_ms")
    for n in (100, 1000, 10000, 50000):
        rows = normalize(
            [
                {
                    "listing_id": i,
                    "current_price": rng.randrange(1, 10000),
                    "in_stock": i % 7 != 0,
                }
                for i in range(1, n + 1)
            ]
        )
        for k in (5, 50):
            assert sort_k(rows, k) == top_k(rows, k)
            timings = []
            for method in (sort_k, top_k):
                timings.append(
                    median(
                        repeat(
                            lambda method=method, rows=rows, k=k: method(rows, k),
                            number=3,
                            repeat=5,
                        )
                    )
                    * 1000
                    / 3
                )
            print(f"{n},{k},{timings[0]:.4f},{timings[1]:.4f}")


if __name__ == "__main__":
    benchmark()
