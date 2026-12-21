import argparse
import socket
import json
import os
import time

from uuid import uuid4
from datetime import datetime, timezone

from hashlib import sha256
from decimal import Decimal
from pathlib import Path
from dotenv import load_dotenv
from database.connection import get_connection
from database.repository import get_or_create_store, get_products, upsert_listing

_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(_ROOT / ".env", override=False)
load_dotenv(_ROOT / "backend" / ".env", override=False)
load_dotenv(_ROOT / "scraper" / ".env", override=False)

from scraper.services.query_builder import build_search_query
from scraper.services.comparison_service import PriceComparisonService


def get_store_ids():

    with get_connection() as connection:
        with connection.cursor() as cursor:

            cursor.execute("SELECT id, name FROM stores")

            return {
                row["name"].strip().casefold(): row["id"]
                for row in cursor.fetchall()
            }

def save_listing(product_id: int, store_id: int, offer: dict):

    url = str(offer["url"])[:1000]

    external_id = f"sync-{product_id}-{store_id}"

    price = Decimal(str(offer["normalized_price"]))

    result = upsert_listing(
        store_id=store_id,
        external_id=external_id,
        url=url,
        current_price=price,
        in_stock=True,
        product_id=product_id
    )

    return result

def notify_price_change(result: dict):

    old_price = result["old_price"]
    new_price = result["new_price"]

    if old_price is None or old_price == new_price:
        return "no_change"

    event = {
        "event_id": str(uuid4()),
        "event": "price_updated",
        "product_id": result["product_id"],
        "listing_id": result["listing_id"],
        "store_id": result["store_id"],
        "old_price": str(old_price),
        "new_price": str(new_price),
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

    secret = os.getenv("TCP_SHARED_SECRET")

    if not secret:
        print("TCP secret not configured:", event["event_id"])
        return "not_sent"

    event["secret"] = secret

    message = json.dumps(event).encode("utf-8")

    if len(message) > 8192:
        return "too_large"

    port = int(os.getenv("TCP_PORT", "9000"))

    for attempt in range(3):

        try:
            with socket.create_connection(
                ("127.0.0.1", port),
                timeout=4
            ) as client:

                client.sendall(message + b"\n")

                with client.makefile("rb") as reader:
                    response = reader.readline(64).decode().strip()

            if response == "queued":
                return response

            if response not in ("busy", ""):
                break

        except OSError:
            print("TCP connection failed:", attempt + 1)

        time.sleep(1)

    print("Notification failed:", event["event_id"])

    return "failed"


def run_once(args):
    products = get_products()
    store_ids = get_store_ids()

    print("Catalog Products:", len(products))
    print("Registered Stores:", len(store_ids))
    print("Store Mapping:", store_ids)

    if not products:
        print("No products found.")
        return

    service = PriceComparisonService()

    for product in products:

        if args.product_id is not None:
            if product["id"] != args.product_id:
                continue

        if "galaxy tab" in product["name"].casefold():
            print("Skipped unsupported product:", product["name"])
            continue

        query = build_search_query(product)

        print("\nProduct ID:", product["id"])
        print("Search Query:", query)

        result = service.search(query)

        print("Search Status:", result["status"])
        print("Matching Summary:", result.get("summary"))

        if result["status"] != "success":

            for category, items in result.get("matching_results", {}).items():

                for item in items:
                    print(category, "|",
                          item["product"]["name"], "|",
                          item["reason"])

            continue

        offers = result["price_analysis"]["ranked_products"]

        valid_count = 0

        for offer in offers:

            store_name = offer["store"].strip().casefold()

            if store_name == "amazon.com.tr":
                store_name = "amazon"

            store_id = store_ids.get(store_name)

            if store_id is None:
                if args.apply:
                    store_id = get_or_create_store(offer["store"])
                    store_ids[store_name] = store_id
                else:
                    print("New Store (will be created on --apply):", offer["store"])
                    store_id = -1

            if not offer.get("url"):
                print("Skipped Product:", offer["name"])
                print("Reason: Missing URL")
                continue

            valid_count += 1

            print("\n--- LISTING PREVIEW ---")
            print("Product ID:", product["id"])
            print("Store ID:", store_id)
            print("Store:", offer["store"])
            print("Price:", offer["normalized_price"])
            print("URL:", offer["url"])
            if args.apply:
                saved = save_listing(
                    product["id"],
                    store_id,
                    offer
                )

                print("Database Result:", saved)

                notification = notify_price_change(saved)

                print("TCP Response:", notification)

        print("\nValid Listings:", valid_count)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--product-id", type=int)
    parser.add_argument(
        "--interval",
        type=int,
        default=0,
        help="Repeat sync every N seconds (0 = run once)",
    )
    args = parser.parse_args()

    try:
        while True:
            run_once(args)
            if args.interval <= 0:
                break
            print(f"\nSleeping {args.interval}s before next sync (Ctrl+C to stop)...")
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nSync loop stopped.")


if __name__ == "__main__":
    main()