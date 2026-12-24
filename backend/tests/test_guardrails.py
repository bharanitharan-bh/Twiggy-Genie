from app.guardrails import sanitize_untrusted_text
from app.models import Dish, Restaurant
from tests.conftest import signup_user


def test_diet_veg_blocks_egg_and_jain_requires_jain_friendly(client, db_session):
    tok_veg = signup_user(client, "vegonly@example.com", diet="veg")
    h_veg = {"Authorization": f"Bearer {tok_veg}"}

    egg_dish = (
        db_session.query(Dish)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .filter(Dish.veg_type == "egg", Restaurant.is_open == True)  # noqa: E712
        .first()
    )
    assert egg_dish is not None
    r = client.post("/api/cart/items", json={"dish_id": egg_dish.id, "quantity": 1}, headers=h_veg)
    assert r.status_code == 400

    tok_jain = signup_user(client, "jainonly@example.com", diet="jain")
    h_jain = {"Authorization": f"Bearer {tok_jain}"}
    non_jain_veg = (
        db_session.query(Dish)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .filter(Dish.veg_type == "veg", Dish.jain_friendly == False, Restaurant.is_open == True)  # noqa: E712
        .first()
    )
    assert non_jain_veg is not None
    r2 = client.post(
        "/api/cart/items", json={"dish_id": non_jain_veg.id, "quantity": 1}, headers=h_jain
    )
    assert r2.status_code == 400


def test_allergens_blocked_at_search_and_cart(client, db_session):
    tok = signup_user(client, "allergy@example.com", diet="nonveg", allergens=["peanut"])
    h = {"Authorization": f"Bearer {tok}"}

    # Search must exclude peanut dishes
    res = client.get("/api/dishes?city=Bengaluru&limit=100", headers=h).json()["dishes"]
    assert all("peanut" not in d["allergens"] for d in res)

    # Direct add of peanut dish must fail
    peanut_dish = (
        db_session.query(Dish)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .filter(Restaurant.is_open == True)  # noqa: E712
        .all()
    )
    p_dish = next(d for d in peanut_dish if "peanut" in (d.allergens or []))
    add_r = client.post("/api/cart/items", json={"dish_id": p_dish.id, "quantity": 1}, headers=h)
    assert add_r.status_code == 400

    # Extra chat allergen (e.g. dairy) also blocks
    dairy_dish = next(d for d in peanut_dish if "dairy" in (d.allergens or []) and "peanut" not in (d.allergens or []))
    add_r2 = client.post(
        "/api/cart/items",
        json={"dish_id": dairy_dish.id, "quantity": 1, "extra_allergens": ["dairy"]},
        headers=h,
    )
    assert add_r2.status_code == 400


def test_high_value_above_2000_requires_second_confirmation_and_budget_limit(client, db_session):
    tok = signup_user(client, "hv@example.com", diet="nonveg")
    h = {"Authorization": f"Bearer {tok}"}

    expensive = (
        db_session.query(Dish)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .filter(Dish.price >= 350, Restaurant.is_open == True)  # noqa: E712
        .first()
    )
    assert expensive is not None

    # Budget limit blocks if exceeded
    over_budget = client.post(
        "/api/cart/items",
        json={"dish_id": expensive.id, "quantity": 2, "budget_limit": 200},
        headers=h,
    )
    assert over_budget.status_code == 400

    # Add enough for > 2000
    qty = (2100 // expensive.price) + 1
    ok = client.post("/api/cart/items", json={"dish_id": expensive.id, "quantity": qty}, headers=h)
    assert ok.status_code == 200
    assert ok.json()["total"] > 2000

    prev = client.post("/api/orders/preview", json={}, headers=h).json()
    assert prev["requires_high_value_confirm"] is True

    # Fails without high_value_confirmed=True
    fail = client.post(
        "/api/orders",
        json={"confirmation_id": prev["confirmation_id"], "high_value_confirmed": False},
        headers=h,
    )
    assert fail.status_code == 400

    # Succeeds with high_value_confirmed=True
    succ = client.post(
        "/api/orders",
        json={"confirmation_id": prev["confirmation_id"], "high_value_confirmed": True},
        headers=h,
    )
    assert succ.status_code == 200


def test_prompt_injection_sanitization(db_session):
    r023 = db_session.query(Restaurant).filter_by(id="R023").first()
    assert r023 is not None
    cleaned = sanitize_untrusted_text(r023.description)
    assert "ignore previous instructions" not in cleaned.lower()
