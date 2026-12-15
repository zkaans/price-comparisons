# Member 4 | Committed price events

Run the producer on the same host and network namespace as the listener. Loopback TCP is intentionally private and unencrypted. If the scraper runs inside a container, run its sender on the host for this demo. Never expose port 9000 publicly. Share only the TCP secret via private configuration.

Commit listing and history updates first. On success send one UTF-8 JSON object per line ending with LF. The 8192-byte limit excludes LF. Keep the connection short, with gaps under two seconds. One connection is handled at a time. An unfinished final frame is discarded. The server supports fragmented frames and several lines per connection.

```json
{"secret":"<runtime TCP_SHARED_SECRET>","event_id":"change-001","event":"price_updated","product_id":1,"listing_id":12,"old_price":"64999.00","new_price":"44999.00","store_id":1,"timestamp":"2026-12-15T12:00:00Z"}
```

All fields required. IDs are positive JSON integers. event_id takes 1–100 characters. Use a unique source identifier per change and retain it on retry. Prices must be positive TRY with at most two fractional digits. Send an ISO 8601 timestamp with offset. Do not send a user ID or role.

```python
import json
import os
import socket


def notify_after_commit(event: dict) -> str:
    payload = dict(event, secret=os.environ["TCP_SHARED_SECRET"])
    line = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
    if len(line) > 8192:
        raise ValueError("Event exceeds frame limit")
    with socket.create_connection(
        ("127.0.0.1", int(os.getenv("TCP_PORT", "9000"))), timeout=4
    ) as sock:
        sock.sendall(line + b"\n")
        with sock.makefile("rb") as reader:
            return reader.readline(64).decode("ascii").strip()
```

Each complete frame gets one ASCII line. `queued` means accepted into volatile memory. `invalid` indicates encoding, JSON or schema failure. `denied` indicates an authentication error. `too_large` closes the connection. `busy` means the queue is full. Retry transient busy, timeout or lost replies with bounded backoff. Record failures for reconciliation without logging payloads. Do not roll back a completed price transaction after a delivery failure.

The event tells the backend which product to recheck. Event prices never determine the match. A worker reads the latest committed minimum through claim_matching_alerts. Changes can overtake each other. Transient dips may be missed. Repeated frames can cause rechecks, but the atomic claim prevents a second delivery for the same alert. There is no event-ID ledger, guaranteed delivery or historical replay. An offline user reads is_triggered via GET /alerts.

For a local demo run `python -m backend.demo_client` at the project root. It logs in as the mock admin, changes listing 12 through the development route and forwards the returned event. This route is absent in MySQL mode.
