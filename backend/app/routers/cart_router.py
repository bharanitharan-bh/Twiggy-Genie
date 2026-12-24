from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.commerce import (
    CommerceError,
    add_to_cart,
    remove_from_cart,
    update_cart_item,
    view_cart,
)
from app.db import get_db
from app.models import User
from app.schemas import AddToCartIn, UpdateCartItemIn

router = APIRouter(prefix="/api/cart", tags=["cart"])


@router.get("")
def api_view_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return view_cart(db, current_user)


@router.post("/items")
def api_add_to_cart(
    payload: AddToCartIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return add_to_cart(
            db,
            current_user,
            dish_id=payload.dish_id,
            quantity=payload.quantity,
            extra_allergens=payload.extra_allergens,
            budget_limit=payload.budget_limit,
        )
    except CommerceError as e:
        raise HTTPException(status_code=e.status_code, detail=e.message) from e


@router.patch("/items/{item_id}")
def api_update_cart_item(
    item_id: str,
    payload: UpdateCartItemIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return update_cart_item(
            db,
            current_user,
            item_or_dish_id=item_id,
            quantity=payload.quantity,
            extra_allergens=payload.extra_allergens,
            budget_limit=payload.budget_limit,
        )
    except CommerceError as e:
        raise HTTPException(status_code=e.status_code, detail=e.message) from e


@router.delete("/items/{item_id}")
def api_remove_cart_item(
    item_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return remove_from_cart(db, current_user, item_id)
    except CommerceError as e:
        raise HTTPException(status_code=e.status_code, detail=e.message) from e
