from datetime import datetime
from app.commerce import IST, is_within_open_hours
from app.models import Dish, Restaurant
from tests.conftest import signup_user


def test_midnight_crossing_hours():
    # 18:00-02:00 IST
    t_23 = datetime(2026, 12, 24, 23, 30, tzinfo=IST)
    t_01 = datetime(2026, 12, 25, 1, 15, tzinfo=IST)
    t_03 = datetime(2026, 12, 25, 3, 0, tzinfo=IST)
    t_14 = datetime(2026, 12, 24, 14, 0, tzinfo=IST)

    assert is_within_open_hours("18:00-02:00", t_23) is True
    assert is_within_open_hours("18:00-02:00", t_01) is True
    assert is_within_open_hours("18:00-02:00", t_03) is False
    assert is_within_open_hours("18:00-02:00", t_14) is False


def test_closed_restaurant_cannot_take_orders(client, db_session):
    tok = signup_user(client, "closedtest@example.com", diet="nonveg")
    h = {"Authorization": f"Bearer {tok}"}

    closed_rest = db_session.query(Restaurant).filter(Restaurant.is_open == False).first()  # noqa: E712
    assert closed_rest is not None
    dish = db_session.query(Dish).filter(Dish.restaurant_id == closed_rest.id).first()
    assert dish is not None

    resp = client.post("/api/cart/items", json={"dish_id": dish.id, "quantity": 1}, headers=h)
    assert resp.status_code == 400
    assert "closed" in resp.json()["detail"].lower()


def test_search_filters_and_eta(client):
    tok = signup_user(client, "searchtest@example.com", diet="veg", city="Bengaluru")
    h = {"Authorization": f"Bearer {tok}"}

    r = client.get("/api/restaurants?city=Bengaluru&min_rating=4.0", headers=h)
    assert r.status_code == 200
    rests = r.json()["restaurants"]
    assert len(rests) > 0
    assert all(x["rating"] >= 4.0 and x["eta_minutes"] > 0 for x in rests)

    d = client.get("/api/dishes?city=Bengaluru&max_price=400&max_eta=45", headers=h)
    assert d.status_code == 200
    dishes = d.json()["dishes"]
    assert len(dishes) > 0
    assert all(x["veg_type"] == "veg" and x["price"] <= 400 and x["eta_minutes"] <= 45 for x in dishes)


def test_preview_single_use_and_cart_change_invalidation(client):
    tok = signup_user(client, "previewtest@example.com", diet="nonveg")
    h = {"Authorization": f"Bearer {tok}"}

    client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=h)
    prev = client.post("/api/orders/preview", json={}, headers=h).json()
    cid = prev["confirmation_id"]

    # Mutate cart -> preview should fail
    client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=h)
    fail_resp = client.post("/api/orders", json={"confirmation_id": cid}, headers=h)
    assert fail_resp.status_code == 400
    assert "changed" in fail_resp.json()["detail"].lower()

    # Re-preview and place
    prev2 = client.post("/api/orders/preview", json={}, headers=h).json()
    ok_resp = client.post("/api/orders", json={"confirmation_id": prev2["confirmation_id"]}, headers=h)
    assert ok_resp.status_code == 200
    assert ok_resp.json()["status"] == "PLACED"

    # Reuse fails
    reuse = client.post("/api/orders", json={"confirmation_id": prev2["confirmation_id"]}, headers=h)
    assert reuse.status_code == 400
