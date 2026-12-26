import secrets
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.db import get_db
from app.guardrails import HIGH_VALUE_THRESHOLD, validate_dish_for_user
from app.models import Dish, GroupOrder, GroupOrderItem, Order, Restaurant, User
from app.order_simulator import simulate_order_lifecycle

router = APIRouter(prefix="/api/groups", tags=["groups"])


class GroupCreateIn(BaseModel):
    city: str | None = None
    restaurant_id: str | None = None


class GroupAddItemIn(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=20)


def _format_group(db: Session, grp: GroupOrder) -> dict:
    rows = (
        db.query(GroupOrderItem, Dish)
        .join(Dish, GroupOrderItem.dish_id == Dish.id)
        .filter(GroupOrderItem.group_id == grp.id)
        .all()
    )
    items = []
    total = 0
    for gi, dish in rows:
        sub = dish.price * gi.quantity
        total += sub
        items.append(
            {
                "id": gi.id,
                "user_id": gi.user_id,
                "member_name": gi.member_name,
                "dish_id": dish.id,
                "dish_name": dish.name,
                "quantity": gi.quantity,
                "unit_price": dish.price,
                "subtotal": sub,
                "veg_type": dish.veg_type,
                "allergens": dish.allergens,
            }
        )
    rest = db.query(Restaurant).filter(Restaurant.id == grp.restaurant_id).first() if grp.restaurant_id else None
    return {
        "id": grp.id,
        "share_code": grp.share_code,
        "host_user_id": grp.host_user_id,
        "restaurant_id": grp.restaurant_id,
        "restaurant_name": rest.name if rest else None,
        "city": grp.city,
        "status": grp.status,
        "order_id": grp.order_id,
        "items": items,
        "total": total,
    }


@router.post("")
def create_group(
    payload: GroupCreateIn = GroupCreateIn(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    code = secrets.token_hex(4).upper()
    grp = GroupOrder(
        share_code=code,
        host_user_id=current_user.id,
        restaurant_id=payload.restaurant_id,
        city=payload.city or current_user.city,
        status="OPEN",
    )
    db.add(grp)
    db.commit()
    db.refresh(grp)
    return _format_group(db, grp)


@router.get("/{share_code}")
def get_group(
    share_code: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    grp = db.query(GroupOrder).filter(GroupOrder.share_code == share_code.upper()).first()
    if not grp:
        raise HTTPException(status_code=404, detail="Group order not found")
    return _format_group(db, grp)


@router.post("/{share_code}/items")
def add_group_item(
    share_code: str,
    payload: GroupAddItemIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    grp = db.query(GroupOrder).filter(GroupOrder.share_code == share_code.upper()).first()
    if not grp:
        raise HTTPException(status_code=404, detail="Group order not found")
    if grp.status != "OPEN":
        raise HTTPException(status_code=400, detail="Group order is already closed")

    dish = db.query(Dish).filter(Dish.id == payload.dish_id).first()
    if not dish:
        raise HTTPException(status_code=404, detail="Dish not found")
    rest = db.query(Restaurant).filter(Restaurant.id == dish.restaurant_id).first()
    if not rest or not rest.is_open:
        raise HTTPException(status_code=400, detail="Restaurant is closed")

    if grp.restaurant_id and grp.restaurant_id != dish.restaurant_id:
        raise HTTPException(status_code=400, detail="Group order is locked to another restaurant")

    # Enforce THIS member's diet and allergens on their items!
    err = validate_dish_for_user(current_user, dish)
    if err:
        raise HTTPException(status_code=400, detail=err)

    if not grp.restaurant_id:
        grp.restaurant_id = dish.restaurant_id

    db.add(
        GroupOrderItem(
            group_id=grp.id,
            user_id=current_user.id,
            member_name=current_user.name,
            dish_id=dish.id,
            quantity=payload.quantity,
        )
    )
    db.commit()
    return _format_group(db, grp)


class GroupCheckoutIn(BaseModel):
    confirm_high_value: bool = False


@router.post("/{share_code}/checkout")
async def checkout_group(
    share_code: str,
    background_tasks: BackgroundTasks,
    payload: GroupCheckoutIn = GroupCheckoutIn(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    grp = db.query(GroupOrder).filter(GroupOrder.share_code == share_code.upper()).first()
    if not grp:
        raise HTTPException(status_code=404, detail="Group order not found")
    if grp.host_user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the group host can place the order")
    if grp.status != "OPEN":
        raise HTTPException(status_code=400, detail="Group order already placed")

    fmt = _format_group(db, grp)
    if not fmt["items"]:
        raise HTTPException(status_code=400, detail="Group order has no items")
    if fmt["total"] > HIGH_VALUE_THRESHOLD and not payload.confirm_high_value:
        raise HTTPException(
            status_code=400,
            detail=f"Group order total ₹{fmt['total']} exceeds ₹{HIGH_VALUE_THRESHOLD}. Set confirm_high_value=true to confirm.",
        )

    order = Order(
        user_id=current_user.id,
        restaurant_id=grp.restaurant_id,
        items=fmt["items"],
        total=fmt["total"],
        address_snapshot={
            "city": current_user.city,
            "address_line": current_user.address_line,
            "lat": current_user.lat,
            "lng": current_user.lng,
        },
        status="PLACED",
        eta_minutes=30,
        preview_id=f"group-{grp.id}",
    )
    db.add(order)
    db.flush()
    grp.status = "ORDERED"
    grp.order_id = order.id
    db.commit()
    background_tasks.add_task(simulate_order_lifecycle, order.id)
    return _format_group(db, grp)
