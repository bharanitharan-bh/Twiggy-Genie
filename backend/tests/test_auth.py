from tests.conftest import signup_user


def test_signup_login_profile(client):
    tok = signup_user(client, "alice@example.com", diet="jain", allergens=["peanut"])
    headers = {"Authorization": f"Bearer {tok}"}

    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    data = me.json()
    assert data["diet"] == "jain"
    assert data["allergens"] == ["peanut"]

    upd = client.put("/api/auth/me", json={"default_budget": 500}, headers=headers)
    assert upd.status_code == 200
    assert upd.json()["default_budget"] == 500

    login = client.post(
        "/api/auth/login", json={"email": "alice@example.com", "password": "password123"}
    )
    assert login.status_code == 200
    assert "access_token" in login.json()


def test_user_isolation_cart_and_orders(client):
    tok_a = signup_user(client, "usera@example.com", diet="nonveg")
    tok_b = signup_user(client, "userb@example.com", diet="nonveg")
    h_a = {"Authorization": f"Bearer {tok_a}"}
    h_b = {"Authorization": f"Bearer {tok_b}"}

    # User A adds D0001 to cart
    res = client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=h_a)
    assert res.status_code == 200, res.text
    assert len(res.json()["items"]) == 1

    # User B's cart is empty
    cart_b = client.get("/api/cart", headers=h_b)
    assert cart_b.status_code == 200
    assert len(cart_b.json()["items"]) == 0

    # User A previews and places order
    prev = client.post("/api/orders/preview", json={}, headers=h_a).json()
    order_a = client.post(
        "/api/orders",
        json={"confirmation_id": prev["confirmation_id"]},
        headers=h_a,
    ).json()

    # User B cannot track User A's order or use User A's confirmation_id
    assert client.get(f"/api/orders/{order_a['order_id']}", headers=h_b).status_code == 404
    assert (
        client.post(
            "/api/orders",
            json={"confirmation_id": prev["confirmation_id"]},
            headers=h_b,
        ).status_code
        == 404
    )


def test_eval_token_creates_fresh_user_with_eggetarian_profile(client):
    resp = client.post(
        "/api/eval/token",
        json={"diet": "eggetarian", "allergens": ["peanut"], "city": "Mumbai", "budget": 450},
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["token"]
    assert token

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    data = me.json()
    assert data["diet"] == "eggetarian"
    assert data["allergens"] == ["peanut"]
    assert data["city"] == "Mumbai"
    assert data["default_budget"] == 450
