import asyncio
from datetime import datetime, timezone
from app.config import settings
from app.db import SessionLocal
from app.models import Order
from app.commerce import ORDER_LIFECYCLE


def advance_order_once(order_id: str) -> str | None:
    db = SessionLocal()
    try:
        order = db.query(Order).filter(Order.id == order_id).first()
        if not order or order.status == "CANCELLED":
            return order.status if order else None
        idx = ORDER_LIFECYCLE.index(order.status) if order.status in ORDER_LIFECYCLE else 0
        if idx < len(ORDER_LIFECYCLE) - 1:
            order.status = ORDER_LIFECYCLE[idx + 1]
            order.updated_at = datetime.now(timezone.utc)
            db.commit()
        return order.status
    finally:
        db.close()


async def simulate_order_lifecycle(order_id: str, step_seconds: float | None = None):
    delay = step_seconds if step_seconds is not None else settings.ORDER_STEP_SECONDS
    for _ in range(len(ORDER_LIFECYCLE) - 1):
        await asyncio.sleep(delay)
        status = advance_order_once(order_id)
        if status is None or status in {"DELIVERED", "CANCELLED"}:
            break
