import asyncio
import json
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.auth import decode_token, get_current_user
from app.commerce import (
    CommerceError,
    cancel_order,
    list_orders,
    place_order,
    preview_order,
    track_order,
)
from app.db import SessionLocal, get_db
from app.models import Order, User
from app.order_simulator import simulate_order_lifecycle
from app.schemas import PlaceOrderIn, PreviewOrderIn

router = APIRouter(prefix="/api/orders", tags=["orders"])


@router.post("/preview")
def api_preview_order(
    payload: PreviewOrderIn = PreviewOrderIn(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return preview_order(
            db,
            current_user,
            extra_allergens=payload.extra_allergens,
            budget_limit=payload.budget_limit,
        )
    except CommerceError as e:
        raise HTTPException(status_code=e.status_code, detail=e.message) from e


@router.post("")
async def api_place_order(
    payload: PlaceOrderIn,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        order = place_order(
            db,
            current_user,
            confirmation_id=payload.confirmation_id,
            high_value_confirmed=payload.high_value_confirmed,
            extra_allergens=payload.extra_allergens,
            budget_limit=payload.budget_limit,
        )
        background_tasks.add_task(simulate_order_lifecycle, order["order_id"])
        return order
    except CommerceError as e:
        raise HTTPException(status_code=e.status_code, detail=e.message) from e


@router.get("")
def api_list_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return {"orders": list_orders(db, current_user)}


@router.get("/{order_id}")
def api_track_order(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return track_order(db, current_user, order_id)
    except CommerceError as e:
        raise HTTPException(status_code=e.status_code, detail=e.message) from e


@router.post("/{order_id}/cancel")
def api_cancel_order(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return cancel_order(db, current_user, order_id)
    except CommerceError as e:
        raise HTTPException(status_code=e.status_code, detail=e.message) from e


@router.get("/{order_id}/stream")
async def api_stream_order(
    order_id: str,
    token: str = Query(...),
):
    """SSE endpoint for G3 live order tracking."""
    user_id = decode_token(token)

    async def event_gen():
        last_status = None
        while True:
            db = SessionLocal()
            try:
                order = (
                    db.query(Order)
                    .filter(Order.id == order_id, Order.user_id == user_id)
                    .first()
                )
                if not order:
                    yield f"data: {json.dumps({'error': 'Order not found'})}\n\n"
                    break
                if order.status != last_status:
                    last_status = order.status
                    payload = {
                        "order_id": order.id,
                        "status": order.status,
                        "eta_minutes": order.eta_minutes,
                        "updated_at": order.updated_at.isoformat() if order.updated_at else None,
                    }
                    yield f"data: {json.dumps(payload)}\n\n"
                if order.status == "DELIVERED":
                    break
            finally:
                db.close()
            await asyncio.sleep(1.0)

    return StreamingResponse(event_gen(), media_type="text/event-stream")
