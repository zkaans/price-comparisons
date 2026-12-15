import csv
from io import StringIO

from backend.algorithms.prices import normalize
from backend.core.errors import Problem, required
from backend.core.meta import BaseService, register_service
from backend.schemas import Checkout, Order, Status

TRANSITIONS = {
    "PENDING": {"CONFIRMED", "CANCELLED"},
    "CONFIRMED": {"SHIPPED", "CANCELLED"},
    "SHIPPED": {"DELIVERED"},
}


def cell(value: str) -> str:
    if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(
        ("\r", "\n", "\t")
    ):
        return "'" + value
    return value


@register_service
class OrderService(BaseService):
    service_id = "orders"

    def create(self, uid: int, body: Checkout) -> dict:
        if len({i.listing_id for i in body.items}) != len(body.items):
            raise Problem(422, "Combine repeated listings")
        for item in body.items:
            row = required(self.repo.get_listing_by_id(item.listing_id), "Listing")
            if not normalize([row])[0]["available"]:
                raise Problem(409, "Unavailable listing")
        # Repository rechecks under lock and calculates final amounts.
        return self.repo.create_order(uid, body.model_dump()["items"])

    def get(self, oid: int, uid: int) -> dict:
        row = required(self.repo.get_order_by_id(oid), "Order")
        if row["user_id"] != uid:
            raise Problem(404, "Order not found")
        return row

    def change(self, oid: int, status: Status) -> dict:
        old = required(self.repo.get_order_by_id(oid), "Order")["status"]
        if status not in TRANSITIONS.get(old, set()):
            raise Problem(409, "Invalid transition")
        return self.repo.update_order_status(oid, status, old)

    def export(self, uid: int) -> bytes:
        buf = StringIO(newline="")
        writer = csv.writer(buf, quoting=csv.QUOTE_ALL)
        writer.writerow(
            [
                "order_id",
                "created_at",
                "status",
                "listing_id",
                "product",
                "store",
                "quantity",
                "unit_price",
                "line_total",
                "order_total",
            ]
        )
        for row in self.repo.get_user_orders(uid):
            order = Order.model_validate(row)
            for line in order.items:
                writer.writerow(
                    [
                        order.id,
                        order.created_at.isoformat(),
                        order.status,
                        line.listing_id,
                        cell(line.product_name),
                        cell(line.store),
                        line.quantity,
                        f"{line.unit_price:.2f}",
                        f"{line.line_total:.2f}",
                        f"{order.total_amount:.2f}",
                    ]
                )
        return buf.getvalue().encode("utf-8-sig")
