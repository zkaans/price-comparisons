# Member 3 | MySQL 8 integration boundary

No database module was present in the reviewed main branch. This is the proposed agreement. Provide synchronous functions at database/repository.py and an importable database package. The backend does not own SQL or start Docker. The adapter validates positional call shapes at startup. If names or row layouts differ, translate them in repositories/adapter.py. All lists are concrete Python lists and rows are dictionaries with the exact keys below. Use positive int IDs, bool flags, Decimal TRY amounts and UTC aware datetime objects. Decode JSON specs to a dict. Return independent snapshots.

## Example row definitions

```python
from datetime import datetime, timezone
from decimal import Decimal

stamp = datetime.now(timezone.utc)
user = dict(
    id=2, email="demo@example.com", role="user", password_hash=stored_argon2_hash
)
category = dict(id=2, name="Telefon")
product = dict(
    id=1,
    name="iPhone 17",
    category_id=2,
    category="Telefon",
    brand="Apple",
    model_code="DEMO-1",
    image_url=None,
    is_active=True,
    specs={"warranty_months": 24},
    description="Example",
)
listing = dict(
    listing_id=12,
    product_id=1,
    store_id=1,
    store="Teknosa",
    current_price=Decimal("64999.00"),
    url="https://example.com/12",
    in_stock=True,
    is_active=True,
)
point = dict(
    listing_id=12, store="Teknosa", recorded_at=stamp, price=Decimal("64999.00")
)
line = dict(
    listing_id=12,
    product_name="iPhone 17",
    store="Teknosa",
    quantity=2,
    unit_price=Decimal("64999.00"),
    line_total=Decimal("129998.00"),
)
order = dict(
    id=3,
    user_id=2,
    created_at=stamp,
    status="PENDING",
    total_amount=line["line_total"],
    items=[line],
)
alert = dict(
    id=5,
    user_id=2,
    product_id=1,
    product_name="iPhone 17",
    target_price=Decimal("45000.00"),
    is_triggered=False,
)
claim = dict(alert, is_triggered=True, current_price=Decimal("44999.00"))
```

| Positional function | Result and semantics |
|---|---|
| create_user(email, password_hash) | user, unique normalized email and forced user role |
| get_user_by_email(email) | user or None. Include hash for login. |
| get_user_by_id(user_id) | user or None. Hash may be omitted here. |
| get_categories() | [category] |
| get_products() | [product] active catalog. Service filters and pages small datasets. |
| get_product_by_id(product_id) | active product or None |
| get_product_prices(product_id) | [listing] including out-of-stock offers, one row per listing ID |
| get_listing_by_id(listing_id) | listing or None, include parent active state in eligibility |
| get_price_history(product_id, days) | [point] for the last days × 24 hours, no future dates |
| create_order(user_id, items) | order. Input example `[{"listing_id":12,"quantity":2}]` |
| get_user_orders(user_id) | [order] filtered by owner, newest first |
| get_order_by_id(order_id) | order or None including user_id for authorization |
| update_order_status(order_id, status, expected_status) | updated order only if status still equals expected_status |
| create_alert(user_id, product_id, target_price) | alert. Reject duplicate pending owner/product/target triples. |
| get_user_alerts(user_id) | [alert] for that owner, include triggered rows |
| delete_alert(alert_id, user_id) | True if removed, False if missing or foreign |
| claim_matching_alerts(product_id) | [claim] only for rows this transaction changed, empty on no match |

Collections return [] when empty. Raise KeyError for missing write references (404), ValueError for uniqueness, availability and compare-and-set conflicts (409), ConnectionError or TimeoutError for availability failures (503). Translate driver exceptions inside the database layer. Unexpected failures produce a generic 500. Never send driver details or credentials to clients.

## Transaction checklist

1. Borrow a connection per operation from a thread-safe pool with bounded waits. Roll back exceptions and always release. Never store one shared cursor in the module.
2. In create_order start one transaction, lock involved records in deterministic ID order, check active parents, stock and positive valid prices, and calculate totals with Decimal. Insert PENDING header and all lines with unit-price snapshots. Commit once. A failure leaves zero new rows. Confirm listing_id as the line reference, historical name/store policy and column precision with the team. The API accepts up to 12 integer digits plus two fractional for offers, 20 plus two for totals. Agree narrower limits before integration if required.
3. Status changes use a conditional write against expected_status to prevent stale transitions. Allowed edges are PENDING to CONFIRMED or CANCELLED, CONFIRMED to SHIPPED or CANCELLED, SHIPPED to DELIVERED. Terminal states have no exits.
4. Serialize competing claims per product. Coordinate the product lock with scraper writes. Within the transaction compute the current minimum over active in-stock positive listings. Lock pending alerts with target at least that minimum, update only previously pending rows, commit and return just those rows with current_price. A second claimant must get no duplicate. Insert duplicates must also be prevented atomically. No separate read-then-mark calls are needed.
5. Verify with two concurrent connections racing the same claim and status update, then induce a failed second order line and verify rollback. Repeat after restart to verify persistence. The mock RLock tests cannot prove MySQL isolation.

Run the team Compose stack from its documented root, install its driver into the backend environment, provision an admin outside public registration, switch mode and check /health. The current catalog reads one offers collection per matched product. For larger catalogs agree a batched retrieval or SQL pagination contract before scaling.
