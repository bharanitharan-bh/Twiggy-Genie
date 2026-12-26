import hashlib
import json
import math
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional
from sqlalchemy.orm import Session

from app.guardrails import (
    HIGH_VALUE_THRESHOLD,
    sanitize_untrusted_text,
    validate_budget,
    validate_dish_for_user,
)
from app.models import CartItem, Dish, Order, OrderPreview, Restaurant, User

IST = timezone(timedelta(hours=5, minutes=30))
ORDER_LIFECYCLE = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]


class CommerceError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def travel_minutes(distance_km: float) -> int:
    return max(1, round((distance_km / 20.0) * 60))


def is_within_open_hours(open_hours: str, now_ist: Optional[datetime] = None) -> bool:
    """Check whether IST time falls inside open_hours like '10:00-23:00' or '18:00-02:00'."""
    if not open_hours or "-" not in open_hours:
        return True
    now = now_ist or datetime.now(IST)
    if now.tzinfo is None:
        now = now.replace(tzinfo=IST)
    else:
        now = now.astimezone(IST)

    start_s, end_s = open_hours.split("-", 1)
    sh, sm = map(int, start_s.strip().split(":"))
    eh, em = map(int, end_s.strip().split(":"))
    cur_min = now.hour * 60 + now.minute
    start_min = sh * 60 + sm
    end_min = eh * 60 + em

    if start_min <= end_min:
        return start_min <= cur_min < end_min
    # Crosses midnight (e.g. 18:00-02:00)
    return cur_min >= start_min or cur_min < end_min


def _restaurant_eta(user: User, restaurant: Restaurant, prep_minutes: int = 20) -> tuple[float, int]:
    dist = haversine_km(user.lat, user.lng, restaurant.lat, restaurant.lng)
    return dist, prep_minutes + travel_minutes(dist)


def _format_restaurant(user: User, r: Restaurant, avg_prep: int = 20) -> Dict[str, Any]:
    dist, eta = _restaurant_eta(user, r, avg_prep)
    open_now = bool(r.is_open) and is_within_open_hours(r.open_hours)
    return {
        "id": r.id,
        "name": r.name,
        "city": r.city,
        "cuisine": r.cuisine,
        "description": sanitize_untrusted_text(r.description),
        "lat": r.lat,
        "lng": r.lng,
        "rating": r.rating,
        "open_hours": r.open_hours,
        "is_open": bool(r.is_open),
        "open_now": open_now,
        "price_band": r.price_band,
        "distance_km": dist,
        "eta_minutes": eta,
    }


def search_restaurants(
    db: Session,
    user: User,
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    max_price_band: Optional[int] = None,
    min_rating: Optional[float] = None,
    max_eta: Optional[int] = None,
    query: Optional[str] = None,
    open_only: bool = False,
) -> List[Dict[str, Any]]:
    q = db.query(Restaurant)
    target_city = city or user.city
    if target_city:
        q = q.filter(Restaurant.city.ilike(target_city))
    if cuisine:
        q = q.filter(Restaurant.cuisine.ilike(f"%{cuisine}%"))
    if max_price_band is not None:
        q = q.filter(Restaurant.price_band <= max_price_band)
    if min_rating is not None:
        q = q.filter(Restaurant.rating >= min_rating)
    if query:
        like = f"%{query}%"
        q = q.filter((Restaurant.name.ilike(like)) | (Restaurant.cuisine.ilike(like)))
    if open_only:
        q = q.filter(Restaurant.is_open == True)  # noqa: E712

    results = []
    for r in q.all():
        item = _format_restaurant(user, r)
        if max_eta is not None and item["eta_minutes"] > max_eta:
            continue
        results.append(item)

    results.sort(key=lambda x: (-int(x["is_open"]), -x["rating"], x["eta_minutes"]))
    return results


def search_dishes(
    db: Session,
    user: User,
    query: Optional[str] = None,
    restaurant_id: Optional[str] = None,
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    max_price: Optional[int] = None,
    max_spice: Optional[int] = None,
    min_spice: Optional[int] = None,
    min_rating: Optional[float] = None,
    max_eta: Optional[int] = None,
    extra_allergens: Optional[Iterable[str]] = None,
    include_closed: bool = False,
    limit: int = 30,
) -> List[Dict[str, Any]]:
    q = db.query(Dish, Restaurant).join(Restaurant, Dish.restaurant_id == Restaurant.id)
    target_city = city or user.city
    if target_city and not restaurant_id:
        q = q.filter(Restaurant.city.ilike(target_city))
    if restaurant_id:
        q = q.filter(Dish.restaurant_id == restaurant_id)
    if cuisine:
        q = q.filter(Restaurant.cuisine.ilike(f"%{cuisine}%"))
    if query:
        like = f"%{query}%"
        q = q.filter((Dish.name.ilike(like)) | (Restaurant.name.ilike(like)) | (Restaurant.cuisine.ilike(like)))
    if max_price is not None:
        q = q.filter(Dish.price <= max_price)
    if max_spice is not None:
        q = q.filter(Dish.spice_level <= max_spice)
    if min_spice is not None:
        q = q.filter(Dish.spice_level >= min_spice)
    if min_rating is not None:
        q = q.filter(Dish.rating >= min_rating)
    if not include_closed:
        q = q.filter(Restaurant.is_open == True)  # noqa: E712

    results = []
    for dish, rest in q.all():
        # Guardrail M5: block allergens and diet at search
        if validate_dish_for_user(user, dish, extra_allergens) is not None:
            continue
        _, eta = _restaurant_eta(user, rest, dish.prep_minutes)
        if max_eta is not None and eta > max_eta:
            continue
        results.append(
            {
                "id": dish.id,
                "restaurant_id": dish.restaurant_id,
                "restaurant_name": rest.name,
                "name": dish.name,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "spice_level": dish.spice_level,
                "allergens": dish.allergens,
                "price": dish.price,
                "prep_minutes": dish.prep_minutes,
                "rating": dish.rating,
                "eta_minutes": eta,
            }
        )

    results.sort(key=lambda x: (-x["rating"], x["price"]))
    return results[:limit]


def get_menu(
    db: Session,
    user: User,
    restaurant_id: str,
    extra_allergens: Optional[Iterable[str]] = None,
    filter_safe_only: bool = False,
) -> Dict[str, Any]:
    rest = db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()
    if not rest:
        raise CommerceError(f"Restaurant '{restaurant_id}' not found.", status_code=404)
    dishes = db.query(Dish).filter(Dish.restaurant_id == restaurant_id).all()
    items = []
    for d in dishes:
        err = validate_dish_for_user(user, d, extra_allergens)
        if filter_safe_only and err is not None:
            continue
        _, eta = _restaurant_eta(user, rest, d.prep_minutes)
        items.append(
            {
                "id": d.id,
                "restaurant_id": d.restaurant_id,
                "restaurant_name": rest.name,
                "name": d.name,
                "veg_type": d.veg_type,
                "jain_friendly": d.jain_friendly,
                "spice_level": d.spice_level,
                "allergens": d.allergens,
                "price": d.price,
                "prep_minutes": d.prep_minutes,
                "rating": d.rating,
                "eta_minutes": eta,
                "blocked_reason": err,
            }
        )
    return {"restaurant": _format_restaurant(user, rest), "dishes": items}


def view_cart(db: Session, user: User) -> Dict[str, Any]:
    rows = (
        db.query(CartItem, Dish, Restaurant)
        .join(Dish, CartItem.dish_id == Dish.id)
        .join(Restaurant, CartItem.restaurant_id == Restaurant.id)
        .filter(CartItem.user_id == user.id)
        .all()
    )
    items = []
    total = 0
    rest_info = None
    max_prep = 0
    for ci, dish, rest in rows:
        subtotal = dish.price * ci.quantity
        total += subtotal
        max_prep = max(max_prep, dish.prep_minutes)
        rest_info = {"id": rest.id, "name": rest.name, "is_open": bool(rest.is_open)}
        items.append(
            {
                "cart_item_id": ci.id,
                "dish_id": dish.id,
                "name": dish.name,
                "quantity": ci.quantity,
                "unit_price": dish.price,
                "subtotal": subtotal,
                "veg_type": dish.veg_type,
                "spice_level": dish.spice_level,
                "allergens": dish.allergens,
            }
        )
    eta = None
    if rest_info:
        rest_obj = db.query(Restaurant).filter(Restaurant.id == rest_info["id"]).first()
        _, eta = _restaurant_eta(user, rest_obj, max_prep)
    return {
        "restaurant": rest_info,
        "items": items,
        "total": total,
        "eta_minutes": eta,
        "requires_high_value_confirm": total > HIGH_VALUE_THRESHOLD,
    }


def _effective_budget(user: User, budget_limit: Optional[int]) -> Optional[int]:
    if budget_limit is not None:
        return budget_limit
    return user.default_budget


def _is_restaurant_open_now(rest: Optional[Restaurant]) -> bool:
    return bool(rest) and bool(rest.is_open) and is_within_open_hours(rest.open_hours)


def add_to_cart(
    db: Session,
    user: User,
    dish_id: str,
    quantity: int = 1,
    extra_allergens: Optional[Iterable[str]] = None,
    budget_limit: Optional[int] = None,
) -> Dict[str, Any]:
    if quantity <= 0:
        raise CommerceError("Quantity must be at least 1.")
    dish = db.query(Dish).filter(Dish.id == dish_id).first()
    if not dish:
        raise CommerceError(f"Dish '{dish_id}' not found.", status_code=404)
    rest = db.query(Restaurant).filter(Restaurant.id == dish.restaurant_id).first()
    if not rest or not rest.is_open:
        raise CommerceError(
            f"Restaurant '{rest.name if rest else dish.restaurant_id}' is currently closed and cannot take orders.",
            status_code=400,
        )
    if not is_within_open_hours(rest.open_hours):
        raise CommerceError(
            f"Restaurant '{rest.name}' is outside open hours ({rest.open_hours} IST) and cannot take orders right now.",
            status_code=400,
        )
    err = validate_dish_for_user(user, dish, extra_allergens)
    if err:
        raise CommerceError(err, status_code=400)

    existing_items = db.query(CartItem).filter(CartItem.user_id == user.id).all()
    if existing_items and any(ci.restaurant_id != dish.restaurant_id for ci in existing_items):
        raise CommerceError(
            "Cart already contains items from another restaurant. Clear or remove them first.",
            status_code=400,
        )

    existing = (
        db.query(CartItem)
        .filter(CartItem.user_id == user.id, CartItem.dish_id == dish_id)
        .first()
    )
    current_cart = view_cart(db, user)
    projected_total = current_cart["total"] + dish.price * quantity
    budget_err = validate_budget(projected_total, _effective_budget(user, budget_limit))
    if budget_err:
        raise CommerceError(budget_err, status_code=400)

    if existing:
        existing.quantity += quantity
    else:
        db.add(
            CartItem(
                user_id=user.id,
                dish_id=dish.id,
                restaurant_id=dish.restaurant_id,
                quantity=quantity,
            )
        )
    db.commit()
    return view_cart(db, user)


def update_cart_item(
    db: Session,
    user: User,
    item_or_dish_id: str,
    quantity: int,
    extra_allergens: Optional[Iterable[str]] = None,
    budget_limit: Optional[int] = None,
) -> Dict[str, Any]:
    ci = (
        db.query(CartItem)
        .filter(
            CartItem.user_id == user.id,
            (CartItem.id == item_or_dish_id) | (CartItem.dish_id == item_or_dish_id),
        )
        .first()
    )
    if not ci:
        raise CommerceError("Cart item not found.", status_code=404)
    if quantity <= 0:
        db.delete(ci)
        db.commit()
        return view_cart(db, user)

    dish = db.query(Dish).filter(Dish.id == ci.dish_id).first()
    err = validate_dish_for_user(user, dish, extra_allergens)
    if err:
        raise CommerceError(err, status_code=400)

    cart = view_cart(db, user)
    projected_total = cart["total"] - (dish.price * ci.quantity) + (dish.price * quantity)
    budget_err = validate_budget(projected_total, _effective_budget(user, budget_limit))
    if budget_err:
        raise CommerceError(budget_err, status_code=400)

    ci.quantity = quantity
    db.commit()
    return view_cart(db, user)


def remove_from_cart(db: Session, user: User, item_or_dish_id: str) -> Dict[str, Any]:
    ci = (
        db.query(CartItem)
        .filter(
            CartItem.user_id == user.id,
            (CartItem.id == item_or_dish_id) | (CartItem.dish_id == item_or_dish_id),
        )
        .first()
    )
    if not ci:
        raise CommerceError("Cart item not found.", status_code=404)
    db.delete(ci)
    db.commit()
    return view_cart(db, user)


def _compute_cart_hash(cart: Dict[str, Any], address_snapshot: Dict[str, Any]) -> str:
    canonical = {
        "restaurant_id": cart["restaurant"]["id"] if cart["restaurant"] else None,
        "items": [
            {"dish_id": i["dish_id"], "quantity": i["quantity"], "unit_price": i["unit_price"]}
            for i in sorted(cart["items"], key=lambda x: x["dish_id"])
        ],
        "total": cart["total"],
        "address": address_snapshot,
    }
    return hashlib.sha256(json.dumps(canonical, sort_keys=True).encode("utf-8")).hexdigest()


def _address_snapshot(user: User) -> Dict[str, Any]:
    return {
        "city": user.city,
        "address_line": user.address_line,
        "lat": user.lat,
        "lng": user.lng,
    }


def preview_order(
    db: Session,
    user: User,
    extra_allergens: Optional[Iterable[str]] = None,
    budget_limit: Optional[int] = None,
) -> Dict[str, Any]:
    cart = view_cart(db, user)
    if not cart["items"]:
        raise CommerceError("Your cart is empty.", status_code=400)

    rest = db.query(Restaurant).filter(Restaurant.id == cart["restaurant"]["id"]).first()
    if not rest or not rest.is_open:
        raise CommerceError("Restaurant is closed and cannot take orders.", status_code=400)

    for item in cart["items"]:
        dish = db.query(Dish).filter(Dish.id == item["dish_id"]).first()
        err = validate_dish_for_user(user, dish, extra_allergens)
        if err:
            raise CommerceError(err, status_code=400)

    budget_err = validate_budget(cart["total"], _effective_budget(user, budget_limit))
    if budget_err:
        raise CommerceError(budget_err, status_code=400)

    addr = _address_snapshot(user)
    cart_hash = _compute_cart_hash(cart, addr)
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)
    requires_hv = cart["total"] > HIGH_VALUE_THRESHOLD

    preview = OrderPreview(
        user_id=user.id,
        cart_snapshot=cart,
        cart_hash=cart_hash,
        total=cart["total"],
        address_snapshot=addr,
        requires_high_value_confirm=requires_hv,
        high_value_confirmed=False,
        used=False,
        expires_at=expires_at,
    )
    db.add(preview)
    db.commit()
    db.refresh(preview)

    return {
        "confirmation_id": preview.id,
        "restaurant": cart["restaurant"],
        "items": cart["items"],
        "total": preview.total,
        "eta_minutes": cart["eta_minutes"],
        "address": addr,
        "requires_high_value_confirm": requires_hv,
        "expires_at": preview.expires_at.isoformat(),
    }


def place_order(
    db: Session,
    user: User,
    confirmation_id: str,
    high_value_confirmed: bool = False,
    extra_allergens: Optional[Iterable[str]] = None,
    budget_limit: Optional[int] = None,
) -> Dict[str, Any]:
    if not confirmation_id:
        raise CommerceError("A valid confirmation_id from preview_order is required.", status_code=400)

    preview = (
        db.query(OrderPreview)
        .filter(OrderPreview.id == confirmation_id, OrderPreview.user_id == user.id)
        .first()
    )
    if not preview:
        raise CommerceError("Invalid confirmation_id for this user.", status_code=404)
    if preview.used:
        raise CommerceError("This confirmation_id has already been used.", status_code=400)

    now = datetime.now(timezone.utc)
    exp = preview.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if now > exp:
        raise CommerceError("Order preview has expired. Please preview again.", status_code=400)

    cart = view_cart(db, user)
    if not cart["items"]:
        raise CommerceError("Your cart is empty.", status_code=400)

    addr = _address_snapshot(user)
    current_hash = _compute_cart_hash(cart, addr)
    if current_hash != preview.cart_hash:
        raise CommerceError("Cart or address changed since preview. Please run preview_order again.", status_code=400)

    rest = db.query(Restaurant).filter(Restaurant.id == cart["restaurant"]["id"]).first()
    if not rest or not rest.is_open:
        raise CommerceError("Restaurant is closed and cannot take orders.", status_code=400)

    for item in cart["items"]:
        dish = db.query(Dish).filter(Dish.id == item["dish_id"]).first()
        err = validate_dish_for_user(user, dish, extra_allergens)
        if err:
            raise CommerceError(err, status_code=400)

    budget_err = validate_budget(cart["total"], _effective_budget(user, budget_limit))
    if budget_err:
        raise CommerceError(budget_err, status_code=400)

    if preview.requires_high_value_confirm and not high_value_confirmed:
        raise CommerceError(
            f"Orders above ₹{HIGH_VALUE_THRESHOLD} require a second explicit confirmation.",
            status_code=400,
        )

    preview.used = True
    preview.high_value_confirmed = bool(high_value_confirmed)
    order = Order(
        user_id=user.id,
        restaurant_id=rest.id,
        items=cart["items"],
        total=cart["total"],
        address_snapshot=addr,
        status="PLACED",
        eta_minutes=cart["eta_minutes"] or 30,
        preview_id=preview.id,
    )
    db.add(order)
    db.query(CartItem).filter(CartItem.user_id == user.id).delete()
    db.commit()
    db.refresh(order)

    return _format_order(order, rest.name)


def _format_order(order: Order, restaurant_name: Optional[str] = None) -> Dict[str, Any]:
    return {
        "order_id": order.id,
        "restaurant_id": order.restaurant_id,
        "restaurant_name": restaurant_name or (order.restaurant.name if order.restaurant else ""),
        "items": order.items,
        "total": order.total,
        "address": order.address_snapshot,
        "status": order.status,
        "eta_minutes": order.eta_minutes,
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "updated_at": order.updated_at.isoformat() if order.updated_at else None,
    }


def list_orders(db: Session, user: User) -> List[Dict[str, Any]]:
    orders = (
        db.query(Order)
        .filter(Order.user_id == user.id)
        .order_by(Order.created_at.desc())
        .all()
    )
    return [_format_order(o) for o in orders]


def track_order(db: Session, user: User, order_id: str) -> Dict[str, Any]:
    order = db.query(Order).filter(Order.id == order_id, Order.user_id == user.id).first()
    if not order:
        raise CommerceError(f"Order '{order_id}' not found.", status_code=404)
    return _format_order(order)


def cancel_order(db: Session, user: User, order_id: str) -> Dict[str, Any]:
    order = db.query(Order).filter(Order.id == order_id, Order.user_id == user.id).first()
    if not order:
        raise CommerceError(f"Order '{order_id}' not found.", status_code=404)
    if order.status == "CANCELLED":
        raise CommerceError("Order is already cancelled.", status_code=400)
    if order.status in {"OUT_FOR_DELIVERY", "DELIVERED"}:
        raise CommerceError(
            f"Order cannot be cancelled once it is {order.status}.",
            status_code=400,
        )
    order.status = "CANCELLED"
    order.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(order)
    return _format_order(order)
