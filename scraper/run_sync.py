"""Sync scraped or demo listings into MySQL and notify Backend TCP port 9000."""

import hashlib
import json
import os
import socket
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit

try:
    from dotenv import load_dotenv

    root = Path(__file__).resolve().parents[1]
    load_dotenv(root / ".env")
    load_dotenv(root / "backend" / ".env")
except ImportError:
    pass

from database.repository import get_or_create_store, get_products, upsert_listing
from scraper.providers.demo_provider import DemoProvider
from scraper.services.data_cleaner import DataCleaner
from scraper.services.data_collector import DataCollector


def build_query(product: dict) -> str:
    parts = [product["name"]]
    specs = product.get("specs") or {}
    if specs.get("ram"):
        parts.append(f"{specs['ram']} RAM")
    if specs.get("ssd"):
        parts.append(f"{specs['ssd']} SSD")
    elif specs.get("storage"):
        parts.append(str(specs["storage"]))
    return " ".join(parts).strip()


def notify_backend(saved: dict) -> None:
    secret = os.getenv("TCP_SHARED_SECRET", "")
    if not secret:
        return
    host = os.getenv("TCP_HOST", "127.0.0.1")
    port = int(os.getenv("TCP_PORT", "9000"))
    frame = {
        "secret": secret,
        "event_id": str(uuid.uuid4()),
        "event": "price_updated",
        "product_id": saved["product_id"],
        "listing_id": saved["listing_id"],
        "store_id": saved["store_id"],
        "old_price": f"{saved['old_price']:.2f}",
        "new_price": f"{saved['new_price']:.2f}",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    try:
        with socket.create_connection((host, port), timeout=4) as sock:
            sock.sendall((json.dumps(frame) + "\n").encode("utf-8"))
            reply = sock.recv(64).decode("utf-8").strip()
            print(f"  TCP event ({saved['listing_id']}): {reply}")
    except OSError as exc:
        print(f"  TCP notify skipped: {exc}")


def main() -> None:
    demo_mode = "--demo" in sys.argv
    cleaner = DataCleaner()
    service = None
    if not demo_mode:
        from scraper.services.comparison_service import PriceComparisonService

        service = PriceComparisonService()

    for prod in get_products():
        query = build_query(prod)
        if demo_mode:
            collector = DataCollector(
                [
                    DemoProvider("Teknosa", "57.999,00 TL", 0.05),
                    DemoProvider("Amazon", "46.999,00 TL", 0.05),
                ]
            )
            matched = [
                {
                    "name": p.name,
                    "store": p.store,
                    "url": p.url,
                    "normalized_price": p.normalized_price,
                }
                for p in cleaner.clean_products(collector.collect_parallel(query))
            ]
        else:
            report = service.search(query)
            matched = [
                item["product"]
                for item in report.get("matching_results", {}).get("matched", [])
            ]

        print(f"[{prod['id']}] {query} -> {len(matched)} matched")
        for item in matched:
            store_name = item["store"]
            url = item.get("url") or f"https://example.com/product/{prod['id']}"
            parsed = urlsplit(url)
            base_url = f"{parsed.scheme}://{parsed.netloc}" if parsed.netloc else "https://example.com"
            store_id = get_or_create_store(store_name, base_url)
            external_id = hashlib.sha256(f"{store_name}:{url or prod['id']}".encode()).hexdigest()[:24]
            saved = upsert_listing(
                store_id=store_id,
                external_id=external_id,
                url=url,
                current_price=Decimal(str(item["normalized_price"])),
                in_stock=True,
                product_id=prod["id"],
            )
            if saved["old_price"] is not None and saved["new_price"] != saved["old_price"]:
                notify_backend(saved)


if __name__ == "__main__":
    main()
