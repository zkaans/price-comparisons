from backend.core.errors import Problem, required
from backend.core.meta import BaseService, register_service
from backend.schemas import Notification, Target


@register_service
class AlertService(BaseService):
    service_id = "alerts"

    def create(self, uid: int, body: Target) -> dict:
        required(self.repo.get_product_by_id(body.product_id), "Product")
        return self.repo.create_alert(uid, body.product_id, body.target_price)

    def delete(self, uid: int, aid: int) -> None:
        if not self.repo.delete_alert(aid, uid):
            raise Problem(404, "Alert not found")


@register_service
class NotificationService(BaseService):
    service_id = "notifications"

    def claim(self, pid: int) -> list[tuple[int, dict]]:
        """Repository reads the live minimum and atomically returns winners."""
        return [
            (
                row["user_id"],
                Notification(alert_id=row["id"], **row).model_dump(mode="json"),
            )
            for row in self.repo.claim_matching_alerts(pid)
        ]
