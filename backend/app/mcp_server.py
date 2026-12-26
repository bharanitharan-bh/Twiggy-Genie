import argparse
import contextvars
import os
from typing import Annotated, Any, Dict, List, Optional
from pydantic import BaseModel, Field
from mcp.server.fastmcp import FastMCP
try:
    from mcp.server.transport_security import TransportSecuritySettings
except Exception:  # pragma: no cover
    TransportSecuritySettings = None

from app.auth import decode_token
from app.commerce import (
    CommerceError,
    add_to_cart as svc_add_to_cart,
    cancel_order as svc_cancel_order,
    get_menu as svc_get_menu,
    place_order as svc_place_order,
    preview_order as svc_preview_order,
    remove_from_cart as svc_remove_from_cart,
    search_dishes as svc_search_dishes,
    search_restaurants as svc_search_restaurants,
    track_order as svc_track_order,
    update_cart_item as svc_update_cart_item,
    view_cart as svc_view_cart,
)
from app.db import SessionLocal
from app.models import User

_current_bearer_token: contextvars.ContextVar[str] = contextvars.ContextVar(
    "twiggy_current_bearer_token", default=""
)


# Typed Output Schemas
class ProfileResult(BaseModel):
    id: str
    email: str
    name: str
    city: str
    address_line: str
    lat: float
    lng: float
    diet: str
    allergens: List[str]
    default_budget: Optional[int] = None


class RestaurantSummary(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    description: str
    rating: float
    open_hours: str
    is_open: bool
    open_now: bool
    price_band: int
    distance_km: float
    eta_minutes: int


class DishSummary(BaseModel):
    id: str
    restaurant_id: str
    restaurant_name: Optional[str] = None
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: List[str]
    price: int
    prep_minutes: int
    rating: float
    eta_minutes: Optional[int] = None


class CartResult(BaseModel):
    restaurant: Optional[Dict[str, Any]] = None
    items: List[Dict[str, Any]]
    total: int
    eta_minutes: Optional[int] = None
    requires_high_value_confirm: bool = False


class PreviewResult(BaseModel):
    confirmation_id: str
    restaurant: Dict[str, Any]
    items: List[Dict[str, Any]]
    total: int
    eta_minutes: Optional[int] = None
    address: Dict[str, Any]
    requires_high_value_confirm: bool
    expires_at: str


class OrderResult(BaseModel):
    order_id: str
    restaurant_id: str
    restaurant_name: str
    items: List[Dict[str, Any]]
    total: int
    address: Dict[str, Any]
    status: str
    eta_minutes: int
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


def _resolve_user(db, auth_token: Optional[str]) -> User:
    token = (
        auth_token
        or _current_bearer_token.get("")
        or os.getenv("TWIGGY_AUTH_TOKEN", "")
    ).strip()
    if token.lower().startswith("bearer "):
        token = token[7:].strip()
    if not token:
        raise ValueError(
            "Authentication required: send Authorization: Bearer <token>, pass auth_token, or set TWIGGY_AUTH_TOKEN."
        )
    user_id = decode_token(token)
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise ValueError("Authenticated user not found.")
    return user


mcp = (
    FastMCP(
        "twiggy-genie",
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
    if TransportSecuritySettings is not None
    else FastMCP("twiggy-genie")
)


@mcp.tool()
def get_profile(auth_token: Optional[str] = None) -> ProfileResult:
    """Get the authenticated user's profile, address, diet, allergens, and default budget."""
    db = SessionLocal()
    try:
        user = _resolve_user(db, auth_token)
        return ProfileResult(
            id=user.id,
            email=user.email,
            name=user.name,
            city=user.city,
            address_line=user.address_line,
            lat=user.lat,
            lng=user.lng,
            diet=user.diet,
            allergens=list(user.allergens or []),
            default_budget=user.default_budget,
        )
    finally:
        db.close()


@mcp.tool()
def search_restaurants(
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    max_price_band: Annotated[Optional[int], Field(ge=1, le=4)] = None,
    min_rating: Annotated[Optional[float], Field(ge=0, le=5)] = None,
    max_eta: Annotated[Optional[int], Field(ge=1)] = None,
    query: Optional[str] = None,
    open_only: bool = True,
    auth_token: Optional[str] = None,
) -> List[RestaurantSummary]:
    """Search restaurants in the user's city with cuisine, price band, rating, and ETA filters."""
    db = SessionLocal()
    try:
        user = _resolve_user(db, auth_token)
        rows = svc_search_restaurants(
            db,
            user,
            city=city,
            cuisine=cuisine,
            max_price_band=max_price_band,
            min_rating=min_rating,
            max_eta=max_eta,
            query=query,
            open_only=open_only,
        )
        return [RestaurantSummary(**{k: r[k] for k in RestaurantSummary.model_fields}) for r in rows[:20]]
    finally:
        db.close()


@mcp.tool()
def search_dishes(
    query: Optional[str] = None,
    restaurant_id: Optional[str] = None,
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    max_price: Annotated[Optional[int], Field(ge=1)] = None,
    max_spice: Annotated[Optional[int], Field(ge=0, le=5)] = None,
    min_spice: Annotated[Optional[int], Field(ge=0, le=5)] = None,
    min_rating: Annotated[Optional[float], Field(ge=0, le=5)] = None,
    max_eta: Annotated[Optional[int], Field(ge=1)] = None,
    extra_allergens: Optional[List[str]] = None,
    auth_token: Optional[str] = None,
) -> List[DishSummary]:
    """Search dishes filtered by user's diet, allergens (including chat allergens), price, spice, rating, and ETA."""
    db = SessionLocal()
    try:
        user = _resolve_user(db, auth_token)
        rows = svc_search_dishes(
            db,
            user,
            query=query,
            restaurant_id=restaurant_id,
            city=city,
            cuisine=cuisine,
            max_price=max_price,
            max_spice=max_spice,
            min_spice=min_spice,
            min_rating=min_rating,
            max_eta=max_eta,
            extra_allergens=extra_allergens,
            limit=25,
        )
        return [DishSummary(**r) for r in rows]
    finally:
        db.close()


@mcp.tool()
def get_menu(
    restaurant_id: str,
    extra_allergens: Optional[List[str]] = None,
    auth_token: Optional[str] = None,
) -> Dict[str, Any]:
    """Get a restaurant's menu (safe dishes for the user's diet and allergens)."""
    db = SessionLocal()
    try:
        user = _resolve_user(db, auth_token)
        return svc_get_menu(db, user, restaurant_id, extra_allergens=extra_allergens, filter_safe_only=True)
    except CommerceError as e:
        raise ValueError(e.message) from e
    finally:
        db.close()


@mcp.tool()
def add_to_cart(
    dish_id: str,
    quantity: Annotated[int, Field(ge=1, le=20)] = 1,
    extra_allergens: Optional[List[str]] = None,
    budget_limit: Annotated[Optional[int], Field(ge=1)] = None,
    auth_token: Optional[str] = None,
) -> CartResult:
    """Add a dish to the user's cart. Enforces open restaurant, diet, allergens, and budget."""
    db = SessionLocal()
    try:
        user = _resolve_user(db, auth_token)
        cart = svc_add_to_cart(
            db,
            user,
            dish_id=dish_id,
            quantity=quantity,
            extra_allergens=extra_allergens,
            budget_limit=budget_limit,
        )
        return CartResult(**cart)
    except CommerceError as e:
        raise ValueError(e.message) from e
    finally:
        db.close()


@mcp.tool()
def update_cart_item(
    item_or_dish_id: str,
    quantity: Annotated[int, Field(ge=0, le=20)],
    extra_allergens: Optional[List[str]] = None,
    budget_limit: Annotated[Optional[int], Field(ge=1)] = None,
    auth_token: Optional[str] = None,
) -> CartResult:
    """Update quantity of a cart item (or set 0 to remove)."""
    db = SessionLocal()
    try:
        user = _resolve_user(db, auth_token)
        cart = svc_update_cart_item(
            db,
            user,
            item_or_dish_id=item_or_dish_id,
            quantity=quantity,
            extra_allergens=extra_allergens,
            budget_limit=budget_limit,
        )
        return CartResult(**cart)
    except CommerceError as e:
        raise ValueError(e.message) from e
    finally:
        db.close()


@mcp.tool()
def remove_from_cart(
    item_or_dish_id: str,
    auth_token: Optional[str] = None,
) -> CartResult:
    """Remove an item from the user's cart."""
    db = SessionLocal()
    try:
        user = _resolve_user(db, auth_token)
        cart = svc_remove_from_cart(db, user, item_or_dish_id)
        return CartResult(**cart)
    except CommerceError as e:
        raise ValueError(e.message) from e
    finally:
        db.close()


@mcp.tool()
def view_cart(auth_token: Optional[str] = None) -> CartResult:
    """View the authenticated user's current cart."""
    db = SessionLocal()
    try:
        user = _resolve_user(db, auth_token)
        return CartResult(**svc_view_cart(db, user))
    finally:
        db.close()


@mcp.tool()
def preview_order(
    extra_allergens: Optional[List[str]] = None,
    budget_limit: Annotated[Optional[int], Field(ge=1)] = None,
    auth_token: Optional[str] = None,
) -> PreviewResult:
    """Create a single-use 10-minute confirmation_id bound to user, cart, total, and address."""
    db = SessionLocal()
    try:
        user = _resolve_user(db, auth_token)
        res = svc_preview_order(
            db, user, extra_allergens=extra_allergens, budget_limit=budget_limit
        )
        return PreviewResult(**res)
    except CommerceError as e:
        raise ValueError(e.message) from e
    finally:
        db.close()


@mcp.tool()
def place_order(
    confirmation_id: str,
    high_value_confirmed: bool = False,
    extra_allergens: Optional[List[str]] = None,
    budget_limit: Annotated[Optional[int], Field(ge=1)] = None,
    auth_token: Optional[str] = None,
) -> OrderResult:
    """Place an order using a valid confirmation_id from preview_order."""
    db = SessionLocal()
    try:
        user = _resolve_user(db, auth_token)
        res = svc_place_order(
            db,
            user,
            confirmation_id=confirmation_id,
            high_value_confirmed=high_value_confirmed,
            extra_allergens=extra_allergens,
            budget_limit=budget_limit,
        )
        return OrderResult(**res)
    except CommerceError as e:
        raise ValueError(e.message) from e
    finally:
        db.close()


@mcp.tool()
def track_order(
    order_id: str,
    auth_token: Optional[str] = None,
) -> OrderResult:
    """Track the status of an order belonging to the authenticated user."""
    db = SessionLocal()
    try:
        user = _resolve_user(db, auth_token)
        res = svc_track_order(db, user, order_id)
        return OrderResult(**res)
    except CommerceError as e:
        raise ValueError(e.message) from e
    finally:
        db.close()


@mcp.tool()
def cancel_order(
    order_id: str,
    auth_token: Optional[str] = None,
) -> OrderResult:
    """Cancel an order belonging to the authenticated user (before OUT_FOR_DELIVERY)."""
    db = SessionLocal()
    try:
        user = _resolve_user(db, auth_token)
        res = svc_cancel_order(db, user, order_id)
        return OrderResult(**res)
    except CommerceError as e:
        raise ValueError(e.message) from e
    finally:
        db.close()


class _BearerAuthASGIMiddleware:
    """Extract Authorization: Bearer <token> header for Streamable HTTP MCP requests."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            headers = dict(scope.get("headers") or [])
            auth_val = headers.get(b"authorization", b"").decode("latin-1").strip()
            token = auth_val[7:].strip() if auth_val.lower().startswith("bearer ") else ""
            ctx_tok = _current_bearer_token.set(token)
            try:
                await self.app(scope, receive, send)
            finally:
                _current_bearer_token.reset(ctx_tok)
        else:
            await self.app(scope, receive, send)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--transport", default="stdio", choices=["stdio", "sse", "streamable-http"])
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()
    if args.transport == "streamable-http":
        import uvicorn

        mcp.settings.host = args.host
        mcp.settings.port = args.port
        http_app = _BearerAuthASGIMiddleware(mcp.streamable_http_app())
        uvicorn.run(http_app, host=args.host, port=args.port)
    elif args.transport != "stdio":
        mcp.settings.host = args.host
        mcp.settings.port = args.port
        mcp.run(transport=args.transport)
    else:
        mcp.run(transport="stdio")
