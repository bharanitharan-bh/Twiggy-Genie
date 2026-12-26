import pytest
from sqlalchemy.orm import sessionmaker

from app import mcp_server
from tests.conftest import signup_user


@pytest.fixture()
def mcp_db(db_engine, monkeypatch):
    Session = sessionmaker(autocommit=False, autoflush=False, bind=db_engine)
    monkeypatch.setattr(mcp_server, "SessionLocal", Session)
    return Session


def test_mcp_has_all_tools():
    expected = {
        "get_profile",
        "search_restaurants",
        "search_dishes",
        "get_menu",
        "add_to_cart",
        "update_cart_item",
        "remove_from_cart",
        "view_cart",
        "preview_order",
        "place_order",
        "track_order",
        "cancel_order",
    }
    tool_names = set(mcp_server.mcp._tool_manager._tools.keys())
    assert expected.issubset(tool_names)


def test_mcp_end_to_end_and_auth(client, mcp_db):
    tok = signup_user(client, "mcpuser@example.com", diet="nonveg", city="Bengaluru")
    tok_other = signup_user(client, "mcpother@example.com", diet="nonveg", city="Bengaluru")

    prof = mcp_server.get_profile(auth_token=tok)
    assert prof.email == "mcpuser@example.com"

    rests = mcp_server.search_restaurants(city="Bengaluru", auth_token=tok)
    assert len(rests) > 0

    dishes = mcp_server.search_dishes(city="Bengaluru", max_price=400, auth_token=tok)
    assert len(dishes) > 0
    dish_id = dishes[0].id
    rest_id = dishes[0].restaurant_id

    menu = mcp_server.get_menu(restaurant_id=rest_id, auth_token=tok)
    assert menu["restaurant"]["id"] == rest_id

    cart = mcp_server.add_to_cart(dish_id=dish_id, quantity=1, auth_token=tok)
    assert cart.total > 0

    cart = mcp_server.update_cart_item(item_or_dish_id=dish_id, quantity=2, auth_token=tok)
    assert cart.items[0]["quantity"] == 2

    viewed = mcp_server.view_cart(auth_token=tok)
    assert viewed.total == cart.total

    prev = mcp_server.preview_order(auth_token=tok)
    assert prev.confirmation_id

    # Other user cannot place using first user's confirmation_id
    with pytest.raises(ValueError):
        mcp_server.place_order(confirmation_id=prev.confirmation_id, auth_token=tok_other)

    order = mcp_server.place_order(confirmation_id=prev.confirmation_id, auth_token=tok)
    assert order.status == "PLACED"

    tracked = mcp_server.track_order(order_id=order.order_id, auth_token=tok)
    assert tracked.order_id == order.order_id

    cancelled = mcp_server.cancel_order(order_id=order.order_id, auth_token=tok)
    assert cancelled.status == "CANCELLED"

    # Add and remove
    mcp_server.add_to_cart(dish_id=dish_id, quantity=1, auth_token=tok)
    after_rm = mcp_server.remove_from_cart(item_or_dish_id=dish_id, auth_token=tok)
    assert len(after_rm.items) == 0
