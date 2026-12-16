"""Stage 10 end-to-end integration tests across all user journeys (isolated DB + mocked SMTP)."""

import smtplib

from app.ml.predict import generate_and_store_predictions
from app.models import Notification, PriceAlert, Wishlist
from app.routes.auth import clear_login_rate_limits


class _MockSMTP:
    sent_count = 0

    def __init__(self, host, port, timeout=15):
        pass

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def ehlo(self):
        pass

    def starttls(self):
        pass

    def login(self, user, password):
        pass

    def send_message(self, msg):
        self.__class__.sent_count += 1


def test_end_to_end_user_journey_stages_1_to_9(app, client, monkeypatch):
    """Verify full cross-stage flow: catalogue -> wishlist -> alerts -> simulator -> Stage 9 tools."""
    clear_login_rate_limits()
    _MockSMTP.sent_count = 0
    app.config["SMTP_HOST"] = "smtp.gmail.com"
    app.config["SMTP_PORT"] = 587
    app.config["SMTP_USERNAME"] = "e2e@example.com"
    app.config["SMTP_PASSWORD"] = "mock-password"
    app.config["MAIL_BACKEND"] = "smtp"
    monkeypatch.setattr(smtplib, "SMTP", _MockSMTP)

    with app.app_context():
        generate_and_store_predictions()

    # 1. Register and browse catalogue + product detail
    reg = client.post(
        "/auth/register",
        data={
            "name": "Isha Nair",
            "email": "isha@example.com",
            "password": "Password123",
            "confirm_password": "Password123",
        },
        follow_redirects=True,
    )
    assert reg.status_code == 200
    assert client.get("/catalogue").status_code == 200
    assert client.get("/products/1").status_code == 200

    # 2. Save product to wishlist via AJAX and set INR target
    wish_resp = client.post("/api/wishlist/toggle", json={"product_id": 1})
    assert wish_resp.status_code == 200
    assert wish_resp.get_json()["in_wishlist"] is True

    target_resp = client.post(
        "/wishlist/target/1",
        data={"target_price_inr": "58000", "next": "/wishlist"},
        follow_redirects=True,
    )
    assert target_resp.status_code == 200

    with app.app_context():
        assert Wishlist.query.count() == 1
        alert = PriceAlert.query.filter_by(product_id=1).first()
        assert alert is not None

    # 3. Simulate price drop on /alerts and verify notification + profile test email
    sim_resp = client.post(
        "/alerts/simulate",
        data={"product_id": "1", "new_price_inr": "52000"},
        follow_redirects=True,
    )
    assert sim_resp.status_code == 200
    sim_html = sim_resp.get_data(as_text=True)
    assert "Simulated demo price update" in sim_html
    assert "SENT" in sim_html

    with app.app_context():
        assert Notification.query.filter_by(status="SENT").count() >= 1

    test_mail_resp = client.post("/auth/profile/test-email", follow_redirects=True)
    assert test_mail_resp.status_code == 200
    assert "Test email sent successfully" in test_mail_resp.get_data(as_text=True)

    # 4. Verify all Stage 9 pages load cleanly for the logged-in user
    for route in ["/compare?ids=1&ids=3", "/calculator", "/calendar", "/dashboard", "/history", "/about"]:
        resp = client.get(route)
        assert resp.status_code == 200, f"Failed route {route}"
        assert "Coming in Stage" not in resp.get_data(as_text=True)
