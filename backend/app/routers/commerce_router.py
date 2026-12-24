from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.commerce import (
    IST,
    CommerceError,
    get_menu,
    search_dishes,
    search_restaurants,
)
from app.db import get_db
from app.models import Order, User

router = APIRouter(prefix="/api", tags=["commerce"])


@router.get("/restaurants")
def api_search_restaurants(
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    max_price_band: Optional[int] = Query(default=None, ge=1, le=4),
    min_rating: Optional[float] = Query(default=None, ge=0, le=5),
    max_eta: Optional[int] = Query(default=None, ge=1),
    query: Optional[str] = None,
    open_only: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return {
        "restaurants": search_restaurants(
            db,
            current_user,
            city=city,
            cuisine=cuisine,
            max_price_band=max_price_band,
            min_rating=min_rating,
            max_eta=max_eta,
            query=query,
            open_only=open_only,
        )
    }


@router.get("/dishes")
def api_search_dishes(
    query: Optional[str] = None,
    restaurant_id: Optional[str] = None,
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    max_price: Optional[int] = Query(default=None, ge=1),
    max_spice: Optional[int] = Query(default=None, ge=0, le=5),
    min_spice: Optional[int] = Query(default=None, ge=0, le=5),
    min_rating: Optional[float] = Query(default=None, ge=0, le=5),
    max_eta: Optional[int] = Query(default=None, ge=1),
    limit: int = Query(default=30, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return {
        "dishes": search_dishes(
            db,
            current_user,
            query=query,
            restaurant_id=restaurant_id,
            city=city,
            cuisine=cuisine,
            max_price=max_price,
            max_spice=max_spice,
            min_spice=min_spice,
            min_rating=min_rating,
            max_eta=max_eta,
            limit=limit,
        )
    }


@router.get("/restaurants/{restaurant_id}/menu")
def api_get_menu(
    restaurant_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return get_menu(db, current_user, restaurant_id)
    except CommerceError as e:
        raise HTTPException(status_code=e.status_code, detail=e.message) from e


@router.get("/suggestions")
def api_suggestions(
    weather: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Bonus: time-of-day, weather, and past-order (G2) contextual suggestions."""
    now_ist = datetime.now(IST)
    hour = now_ist.hour
    if 6 <= hour < 11:
        time_slot = "breakfast"
        hint = "Idli, Dosa, Poha & Filter Coffee"
        query_term = "Dosa"
    elif 11 <= hour < 16:
        time_slot = "lunch"
        hint = "Thalis, Biryani & Bowls"
        query_term = "Biryani"
    elif 16 <= hour < 19:
        time_slot = "evening snacks"
        hint = "Chaat, Samosa & Chai-time bites"
        query_term = "Chaat"
    elif 19 <= hour < 23:
        time_slot = "dinner"
        hint = "Curries, Naan & Comfort Dinners"
        query_term = "Paneer"
    else:
        time_slot = "late night"
        hint = "Late-night cravings (open till 02:00 IST)"
        query_term = "Biryani"

    weather_note = None
    if weather:
        w = weather.lower()
        if "rain" in w or "monsoon" in w:
            weather_note = "Rainy weather pick: hot pakoras, soups & masala chai!"
            query_term = "Pakora"
        elif "hot" in w or "sunny" in w:
            weather_note = "Warm day pick: light bowls, lassi & fresh salads!"
        elif "cold" in w:
            weather_note = "Chilly weather pick: hot curries & soups!"

    dishes = search_dishes(db, current_user, query=query_term, limit=6)
    if not dishes:
        dishes = search_dishes(db, current_user, limit=6)

    past_orders = (
        db.query(Order)
        .filter(Order.user_id == current_user.id)
        .order_by(Order.created_at.desc())
        .limit(3)
        .all()
    )
    usual = None
    if past_orders:
        last = past_orders[0]
        usual = {
            "restaurant_id": last.restaurant_id,
            "restaurant_name": last.restaurant.name if last.restaurant else last.restaurant_id,
            "items": last.items,
            "prompt": f"Your usual from {last.restaurant.name if last.restaurant else last.restaurant_id}?",
        }

    return {
        "time_slot": time_slot,
        "ist_time": now_ist.strftime("%H:%M IST"),
        "hint": hint,
        "weather_note": weather_note,
        "usual": usual,
        "suggested_dishes": dishes,
    }
