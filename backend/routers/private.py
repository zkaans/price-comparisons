from fastapi import APIRouter, Depends, Response
from pydantic import PositiveInt

from backend.core.dependencies import get_current_user, require_admin, service
from backend.schemas import (
    Alert,
    Change,
    Checkout,
    Credentials,
    Order,
    ProfileUpdate,
    Register,
    Target,
    Token,
    User,
)
from backend.services.accounts import AuthService
from backend.services.alerts import AlertService
from backend.services.orders import OrderService

router = APIRouter()
auth = service("auth")
orders = service("orders")
alerts = service("alerts")
current = Depends(get_current_user)


@router.post("/auth/register", tags=["Authentication"], status_code=201)
def register(body: Register, s: AuthService = auth) -> User:
    """Create a regular account with a 10–128 character password."""
    return s.register(body)


@router.post("/auth/login", tags=["Authentication"])
def login(body: Credentials, s: AuthService = auth) -> Token:
    """Exchange JSON credentials for a signed access token."""
    return s.login(body)


@router.get("/auth/me", tags=["Authentication"])
def me(user: User = current) -> User:
    """Read the current account without its password hash."""
    return user


@router.patch("/auth/me", tags=["Authentication"])
def update_me(body: ProfileUpdate, user: User = current, s: AuthService = auth) -> User:
    """Update the current account's display name."""
    return s.update_profile(user.id, body)


@router.post("/orders", tags=["Orders"], status_code=201)
def checkout(body: Checkout, user: User = current, s: OrderService = orders) -> Order:
    """Simulate checkout at authoritative transaction-time prices."""
    return s.create(user.id, body)


@router.get("/orders", tags=["Orders"])
def purchases(user: User = current, s: OrderService = orders) -> list[Order]:
    """List only your purchases, newest first."""
    return s.repo.get_user_orders(user.id)


@router.get(
    "/orders/export",
    tags=["Orders"],
    response_class=Response,
    responses={200: {"content": {"text/csv": {"schema": {"type": "string"}}}}},
)
def export(user: User = current, s: OrderService = orders) -> Response:
    """Download your order lines as UTF-8 CSV."""
    return Response(
        s.export(user.id),
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="orders.csv"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/orders/{order_id}", tags=["Orders"])
def purchase(
    order_id: PositiveInt, user: User = current, s: OrderService = orders
) -> Order:
    """Read one of your own orders."""
    return s.get(order_id, user.id)


@router.patch(
    "/orders/{order_id}/status", tags=["Orders"], dependencies=[Depends(require_admin)]
)
def change(order_id: PositiveInt, body: Change, s: OrderService = orders) -> Order:
    """Advance an order or cancel before shipment. Admin only."""
    return s.change(order_id, body.status)


@router.post("/alerts", tags=["Price Alerts"], status_code=201)
def watch(body: Target, user: User = current, s: AlertService = alerts) -> Alert:
    """Create a one-shot alert evaluated on the next price event."""
    return s.create(user.id, body)


@router.get("/alerts", tags=["Price Alerts"])
def watches(user: User = current, s: AlertService = alerts) -> list[Alert]:
    """Read pending and triggered alerts, including offline matches."""
    return s.repo.get_user_alerts(user.id)


@router.delete("/alerts/{alert_id}", tags=["Price Alerts"], status_code=204)
def remove(
    alert_id: PositiveInt, user: User = current, s: AlertService = alerts
) -> None:
    """Remove your own alert."""
    s.delete(user.id, alert_id)
