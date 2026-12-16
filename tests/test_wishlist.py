"""Stage 7 wishlist tests: AJAX/fallback toggle, target saving, and per-user isolation."""

from app.models import PriceAlert, Wishlist
from app.routes.auth import clear_login_rate_limits


def _register_and_login(client, name, email, password="Password123"):
    client.post(
        "/auth/register",
        data={
            "name": name,
            "email": email,
            "password": password,
            "confirm_password": password,
        },
    )


def test_unauthenticated_wishlist_api_returns_401_json(client):
    """Unauthenticated AJAX wishlist call returns friendly 401 JSON with login_url."""
    resp = client.post("/api/wishlist/toggle", json={"product_id": 1})
    assert resp.status_code == 401
    data = resp.get_json()
    assert data["login_url"] == "/auth/login"


def test_wishlist_ajax_and_fallback_toggle_and_target_price(app, client):
    """Authenticated user can toggle wishlist via AJAX/form and save INR target prices."""
    clear_login_rate_limits()
    _register_and_login(client, "Meera", "meera@example.com")

    # AJAX add
    add_resp = client.post("/api/wishlist/toggle", json={"product_id": 1})
    assert add_resp.status_code == 200
    add_data = add_resp.get_json()
    assert add_data["in_wishlist"] is True
    assert add_data["wishlist_count"] == 1

    # Set INR target price
    target_resp = client.post(
        "/wishlist/target/1",
        data={"target_price_inr": "50000", "next": "/wishlist"},
        follow_redirects=True,
    )
    assert target_resp.status_code == 200
    html = target_resp.get_data(as_text=True)
    assert "Samsung Galaxy S24 5G" in html
    assert "Total Potential Savings" in html

    with app.app_context():
        alert = PriceAlert.query.filter_by(product_id=1).first()
        assert alert is not None
        assert alert.target_price_inr == 50000.0

    # Invalid negative target price rejected gracefully
    bad_target = client.post(
        "/wishlist/target/1",
        data={"target_price_inr": "-100", "next": "/wishlist"},
        follow_redirects=True,
    )
    assert "Target price must be greater than ₹0." in bad_target.get_data(as_text=True)

    # Non-AJAX fallback toggle removes item
    rem_resp = client.post("/wishlist/toggle/1", data={"next": "/wishlist"}, follow_redirects=True)
    assert rem_resp.status_code == 200
    with app.app_context():
        assert Wishlist.query.count() == 0


def test_wishlist_strict_per_user_isolation(app, client):
    """User B cannot view, toggle tracking on, or delete User A's wishlist item."""
    clear_login_rate_limits()
    _register_and_login(client, "User A", "usera@example.com")
    client.post("/api/wishlist/toggle", json={"product_id": 3})

    with app.app_context():
        user_a_entry = Wishlist.query.filter_by(product_id=3).first()
        assert user_a_entry is not None
        entry_id = user_a_entry.id

    client.post("/auth/logout")
    _register_and_login(client, "User B", "userb@example.com")

    # User B's wishlist page must not show User A's item
    b_html = client.get("/wishlist").get_data(as_text=True)
    assert "Lenovo IdeaPad Slim 5" not in b_html
    assert "Your wishlist is empty" in b_html

    # User B cannot toggle or remove User A's wishlist item ID
    assert client.post(f"/wishlist/track/{entry_id}").status_code == 404
    assert client.post(f"/wishlist/remove/{entry_id}").status_code == 404

    with app.app_context():
        assert Wishlist.query.filter_by(id=entry_id).first() is not None
