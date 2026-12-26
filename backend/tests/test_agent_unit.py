from sqlalchemy.orm import sessionmaker
import pytest

from app import mcp_server
from app.agent import (
    _call_mcp_tool,
    _update_session_from_user_message,
    extract_chat_allergens,
    extract_chat_budget,
    get_or_create_session,
    is_confirmation_message,
)
from app.models import Dish, Restaurant, User
from tests.conftest import signup_user


@pytest.fixture()
def mcp_db(db_engine, monkeypatch):
    Session = sessionmaker(autocommit=False, autoflush=False, bind=db_engine)
    monkeypatch.setattr(mcp_server, "SessionLocal", Session)
    return Session


def test_chat_budget_and_allergen_extraction():
    assert extract_chat_budget("order something spicy under 300") == 300
    assert extract_chat_budget("kuch veg dikhao ₹500 ke andar") == 500
    assert "peanut" in extract_chat_allergens("no peanuts please, I am allergic to dairy")
    assert "dairy" in extract_chat_allergens("no peanuts please, I am allergic to dairy")


def test_confirmation_gate_blocks_place_order_until_user_confirms(client, db_session, mcp_db):
    tok = signup_user(client, "gate@example.com", diet="nonveg")
    user = db_session.query(User).filter_by(email="gate@example.com").first()
    session = get_or_create_session(db_session, user)

    # Add dish & preview
    _call_mcp_tool("add_to_cart", {"dish_id": "D0001", "quantity": 1}, tok, session, db_session, user, False)
    prev_out, prev_flag, _ = _call_mcp_tool("preview_order", {}, tok, session, db_session, user, False)
    assert "confirmation_id" in prev_out
    assert prev_flag is True

    # Calling place_order in the same turn MUST be blocked
    blocked, _, _ = _call_mcp_tool(
        "place_order", {"confirmation_id": prev_out["confirmation_id"]}, tok, session, db_session, user, prev_flag
    )
    assert "error" in blocked and "BLOCKED" in blocked["error"]

    # Non-confirming or modifying next message still blocked
    assert is_confirmation_message("yes, actually swap the paneer for something milder") is False
    _update_session_from_user_message(db_session, session, "yes, actually swap the paneer for something milder")
    blocked2, _, _ = _call_mcp_tool(
        "place_order", {"confirmation_id": prev_out["confirmation_id"]}, tok, session, db_session, user, False
    )
    assert "error" in blocked2 and "BLOCKED" in blocked2["error"]

    _update_session_from_user_message(db_session, session, "what is the ETA?")
    blocked3, _, _ = _call_mcp_tool(
        "place_order", {"confirmation_id": prev_out["confirmation_id"]}, tok, session, db_session, user, False
    )
    assert "error" in blocked3 and "BLOCKED" in blocked3["error"]

    # Confirming message unlocks place_order
    _update_session_from_user_message(db_session, session, "yes, place it")
    placed, _, oid = _call_mcp_tool(
        "place_order", {"confirmation_id": prev_out["confirmation_id"]}, tok, session, db_session, user, False
    )
    assert oid is not None
    assert placed["status"] == "PLACED"


def test_group_order_enforces_each_members_diet_and_allergens(client, db_session):
    tok_host = signup_user(client, "ghost@example.com", diet="nonveg")
    tok_jain = signup_user(client, "gjain@example.com", diet="jain", allergens=["peanut"])
    h_host = {"Authorization": f"Bearer {tok_host}"}
    h_jain = {"Authorization": f"Bearer {tok_jain}"}

    grp = client.post("/api/groups", json={}, headers=h_host).json()
    code = grp["share_code"]

    # Host (nonveg) adds an open-restaurant nonveg or any dish from R001
    r001_dishes = db_session.query(Dish).filter(Dish.restaurant_id == "R001").all()
    non_jain = next(d for d in r001_dishes if not d.jain_friendly)
    jain_safe = next(d for d in r001_dishes if d.veg_type == "veg" and d.jain_friendly and "peanut" not in (d.allergens or []))

    # Host adds non-jain dish -> OK
    assert client.post(f"/api/groups/{code}/items", json={"dish_id": non_jain.id, "quantity": 1}, headers=h_host).status_code == 200

    # Jain member tries to add non-jain dish -> BLOCKED
    assert client.post(f"/api/groups/{code}/items", json={"dish_id": non_jain.id, "quantity": 1}, headers=h_jain).status_code == 400

    # Jain member adds jain-safe dish -> OK
    assert client.post(f"/api/groups/{code}/items", json={"dish_id": jain_safe.id, "quantity": 1}, headers=h_jain).status_code == 200

    # Host checks out
    done = client.post(f"/api/groups/{code}/checkout", headers=h_host)
    assert done.status_code == 200
    assert done.json()["status"] == "ORDERED"
