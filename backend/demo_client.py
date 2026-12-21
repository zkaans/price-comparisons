"""Simulate a committed price update (mock or MySQL) and send its event over TCP."""

import argparse
from decimal import Decimal
import json
import socket

import httpx

from backend.config import Settings


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--listing", type=int, default=12)
    parser.add_argument("--price", default="44999.00")
    args = parser.parse_args()
    cfg = Settings()
    if not cfg.enable_tcp_server:
        parser.error("Enable TCP server (ENABLE_TCP_SERVER=true)")

    if cfg.repository_mode == "mysql":
        from database.repository import update_listing_price

        raw = update_listing_price(args.listing, Decimal(args.price))
        event = {
            **raw,
            "old_price": str(raw["old_price"]),
            "new_price": str(raw["new_price"]),
        }
    else:
        with httpx.Client(base_url="http://127.0.0.1:8000", trust_env=False) as client:
            login = client.post(
                "/auth/login",
                json={
                    "email": "admin@example.com",
                    "password": cfg.mock_password.get_secret_value(),
                },
            )
            token = login.raise_for_status().json()["access_token"]
            response = client.patch(
                f"/dev/listings/{args.listing}",
                json={"new_price": args.price},
                headers={"Authorization": "Bearer " + token},
            )
            event = response.raise_for_status().json()

    event["secret"] = cfg.tcp_shared_secret.get_secret_value()
    with socket.create_connection((cfg.tcp_host, cfg.tcp_port), timeout=4) as sock:
        sock.sendall((json.dumps(event) + "\n").encode())
        with sock.makefile("rb") as stream:
            result = stream.readline(64).decode().strip()
            if result != "queued":
                raise SystemExit(f"Event rejected: {result}")
            print("Committed and queued", event["event_id"])


if __name__ == "__main__":
    main()
