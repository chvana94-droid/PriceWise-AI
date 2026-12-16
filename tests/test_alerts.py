"""Stage 8 tests: alerts CRUD, 3 notification types, dedupe, mocked SMTP, simulator, and scheduler."""

from datetime import date, timedelta
import smtplib

from app import _init_scheduler, create_app
from app import extensions
from app.extensions import db
from app.models import Notification, Prediction, PriceAlert, PriceHistory
from app.routes.auth import clear_login_rate_limits
from app.services.alert_service import evaluate_alerts_for_product, simulate_price_change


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


class _DummySMTP:
    """In-memory mock for smtplib.SMTP recording sent EmailMessage objects."""

    sent_messages = []
    should_fail = False

    def __init__(self, host, port, timeout=15):
        self.host = host
        self.port = port

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def ehlo(self):
        pass

    def starttls(self):
        pass

    def login(self, user, password):
        if self.should_fail:
            raise smtplib.SMTPAuthenticationError(535, b"Mock auth failure")

    def send_message(self, msg):
        if self.should_fail:
            raise smtplib.SMTPException("Mock send error")
        self.__class__.sent_messages.append(msg)


def _configure_mock_smtp(app, monkeypatch, should_fail=False):
    _DummySMTP.sent_messages = []
    _DummySMTP.should_fail = should_fail
    app.config["SMTP_HOST"] = "smtp.gmail.com"
    app.config["SMTP_PORT"] = 587
    app.config["SMTP_USERNAME"] = "demo-sender@example.com"
    app.config["SMTP_PASSWORD"] = "super-secret-app-pw"
    app.config["MAIL_BACKEND"] = "smtp"
    monkeypatch.setattr(smtplib, "SMTP", _DummySMTP)


def test_alerts_crud_and_per_user_isolation(app, client):
    """Authenticated user can create, edit, toggle, and delete alerts; other users get 404."""
    clear_login_rate_limits()
    _register_and_login(client, "Ananya", "ananya@example.com")

    # Create alert
    create_resp = client.post(
        "/alerts/create",
        data={
            "product_id": "1",
            "target_price_inr": "55000",
            "notify_on_target": "on",
            "notify_on_drop": "on",
            "notify_on_prediction": "on",
        },
        follow_redirects=True,
    )
    assert create_resp.status_code == 200
    assert "Price alert created" in create_resp.get_data(as_text=True)

    with app.app_context():
        alert = PriceAlert.query.filter_by(product_id=1).first()
        assert alert is not None
        assert alert.target_price_inr == 55000.0
        alert_id = alert.id

    # Edit alert
    edit_resp = client.post(
        f"/alerts/{alert_id}/edit",
        data={
            "target_price_inr": "52000",
            "notify_on_target": "on",
        },
        follow_redirects=True,
    )
    assert edit_resp.status_code == 200
    assert "Updated alert" in edit_resp.get_data(as_text=True)
    with app.app_context():
        edited = db.session.get(PriceAlert, alert_id)
        assert edited.target_price_inr == 52000.0
        assert edited.notify_on_target is True
        assert edited.notify_on_drop is False
        assert edited.notify_on_prediction is False

    # Toggle alert off and back on
    client.post(f"/alerts/{alert_id}/toggle")
    with app.app_context():
        assert db.session.get(PriceAlert, alert_id).is_active is False
    client.post(f"/alerts/{alert_id}/toggle")
    with app.app_context():
        assert db.session.get(PriceAlert, alert_id).is_active is True

    # Strict ownership check for another user
    client.post("/auth/logout")
    _register_and_login(client, "Vikram", "vikram@example.com")
    assert client.post(f"/alerts/{alert_id}/edit", data={"target_price_inr": "1000", "notify_on_target": "on"}).status_code == 404
    assert client.post(f"/alerts/{alert_id}/toggle").status_code == 404
    assert client.post(f"/alerts/{alert_id}/delete").status_code == 404

    # Original owner deletes alert
    client.post("/auth/logout")
    client.post("/auth/login", data={"email": "ananya@example.com", "password": "Password123"})
    del_resp = client.post(f"/alerts/{alert_id}/delete", follow_redirects=True)
    assert del_resp.status_code == 200
    with app.app_context():
        assert db.session.get(PriceAlert, alert_id) is None


def test_all_three_notification_types_and_dedupe(app, client, monkeypatch):
    """Verify TARGET_REACHED, ACTUAL_DROP, PREDICTED_DROP, templates, and duplicate prevention."""
    clear_login_rate_limits()
    _configure_mock_smtp(app, monkeypatch, should_fail=False)
    _register_and_login(client, "Kabir", "kabir@example.com")

    with app.app_context():
        latest = PriceHistory.query.filter_by(product_id=1).order_by(PriceHistory.date.desc()).first()
        # Set target above the simulated drop price so TARGET_REACHED and ACTUAL_DROP both trigger
        target = round(float(latest.price_inr) * 0.88, 2)

    client.post(
        "/alerts/create",
        data={
            "product_id": "1",
            "target_price_inr": str(int(target)),
            "notify_on_target": "on",
            "notify_on_drop": "on",
            "notify_on_prediction": "on",
        },
    )

    with app.app_context():
        latest = PriceHistory.query.filter_by(product_id=1).order_by(PriceHistory.date.desc()).first()
        sim_price = round(float(latest.price_inr) * 0.85, 2)
        next_date = latest.date + timedelta(days=1)

        # Insert simulated drop + strong predicted drop forecast so all 3 types evaluate
        db.session.add(
            PriceHistory(
                product_id=1,
                date=next_date,
                price_inr=sim_price,
                discount_pct=20.0,
                seller="PriceWise Demo Simulator",
                demand_indicator=0.8,
                data_source="simulated_update",
            )
        )
        Prediction.query.filter_by(product_id=1).delete()
        db.session.add(
            Prediction(
                product_id=1,
                horizon_days=15,
                target_date=next_date + timedelta(days=15),
                predicted_price_inr=round(sim_price * 0.90, 2),
                lower_bound_inr=round(sim_price * 0.88, 2),
                upper_bound_inr=round(sim_price * 0.92, 2),
                model_name="XGBoost",
                model_version="v1.0",
            )
        )
        db.session.commit()

        summary_1 = evaluate_alerts_for_product(1)
        assert summary_1["SENT"] == 3

        notifs = Notification.query.order_by(Notification.id.asc()).all()
        types = {n.type for n in notifs}
        assert types == {"TARGET_REACHED", "ACTUAL_DROP", "PREDICTED_DROP"}
        assert all(n.status == "SENT" for n in notifs)

        # Predicted drop HTML & text must clearly label it as an estimate, not an actual drop
        pred_msg = next(m for m in _DummySMTP.sent_messages if "ML Forecast Estimate" in m["Subject"])
        html_part = pred_msg.get_body(preferencelist=("html",)).get_content()
        assert "not an actual" in html_part.lower()

        alert = PriceAlert.query.filter_by(product_id=1).first()
        assert alert.last_notified_price == sim_price

        # Running evaluation again at same price or slightly higher price must NOT resend
        summary_2 = evaluate_alerts_for_product(1)
        assert summary_2["SENT"] == 0
        assert len(_DummySMTP.sent_messages) == 3

        # Simulate a higher price on next day -> last_notified_price prevents duplicate alert & logs SKIPPED
        db.session.add(
            PriceHistory(
                product_id=1,
                date=next_date + timedelta(days=1),
                price_inr=round(sim_price + 200.0, 2),
                discount_pct=15.0,
                seller="PriceWise Demo Simulator",
                demand_indicator=0.7,
                data_source="simulated_update",
            )
        )
        db.session.commit()
        summary_3 = evaluate_alerts_for_product(1)
        assert summary_3["SENT"] == 0
        assert summary_3["SKIPPED"] >= 1


def test_missing_smtp_and_failed_smtp_handling(app, client, monkeypatch):
    """Missing SMTP logs SKIPPED; SMTP failure logs FAILED without leaking password."""
    clear_login_rate_limits()
    _register_and_login(client, "Neha", "neha@example.com")
    client.post(
        "/alerts/create",
        data={"product_id": "2", "target_price_inr": "999999", "notify_on_target": "on"},
    )

    # Case 1: Unconfigured SMTP -> SKIPPED, test-email shows friendly warning
    app.config["SMTP_USERNAME"] = ""
    app.config["SMTP_PASSWORD"] = ""
    test_warn = client.post("/auth/profile/test-email", follow_redirects=True)
    assert "Email settings are not configured yet" in test_warn.get_data(as_text=True)

    with app.app_context():
        res_skip = evaluate_alerts_for_product(2)
        assert res_skip["SKIPPED"] == 1
        row = Notification.query.filter_by(product_id=2).first()
        assert row.status == "SKIPPED"

    # Case 2: Configured SMTP that fails -> FAILED logged, secret never exposed
    _configure_mock_smtp(app, monkeypatch, should_fail=True)
    with app.app_context():
        # Add a new day price so dedupe_key is fresh
        latest = PriceHistory.query.filter_by(product_id=2).order_by(PriceHistory.date.desc()).first()
        db.session.add(
            PriceHistory(
                product_id=2,
                date=latest.date + timedelta(days=1),
                price_inr=float(latest.price_inr) - 500.0,
                discount_pct=10.0,
                data_source="simulated_update",
            )
        )
        db.session.commit()
        res_fail = evaluate_alerts_for_product(2)
        assert res_fail["FAILED"] == 1
        failed_row = Notification.query.filter_by(product_id=2, status="FAILED").first()
        assert failed_row is not None
        assert "super-secret-app-pw" not in (failed_row.error_message or "")


def test_web_simulator_and_profile_test_email(app, client, monkeypatch):
    """Demo simulator route updates DB, triggers notifications, and shows history on /alerts."""
    clear_login_rate_limits()
    _configure_mock_smtp(app, monkeypatch, should_fail=False)
    _register_and_login(client, "Dev", "dev@example.com")

    # Profile test-email succeeds with mocked SMTP
    test_ok = client.post("/auth/profile/test-email", follow_redirects=True)
    assert test_ok.status_code == 200
    assert "Test email sent successfully" in test_ok.get_data(as_text=True)
    assert len(_DummySMTP.sent_messages) == 1

    # Create alert and run web simulator
    client.post(
        "/alerts/create",
        data={
            "product_id": "3",
            "target_price_inr": "50000",
            "notify_on_target": "on",
            "notify_on_drop": "on",
        },
    )
    sim_resp = client.post(
        "/alerts/simulate",
        data={"product_id": "3", "new_price_inr": "42000"},
        follow_redirects=True,
    )
    assert sim_resp.status_code == 200
    html = sim_resp.get_data(as_text=True)
    assert "Simulated demo price update" in html
    assert "TARGET_REACHED" in html
    assert "SENT" in html


def test_scheduler_prevents_duplicate_startup(tmp_path):
    """APScheduler starts at most once per process and shuts down cleanly."""
    prev_sched = extensions.scheduler
    extensions.scheduler = None
    try:
        app = create_app("testing")
        app.config["TESTING"] = False
        app.config["SCHEDULER_ENABLED"] = True
        app.config["DEBUG"] = False

        _init_scheduler(app)
        first_sched = extensions.scheduler
        assert first_sched is not None and first_sched.running

        # Second call must not replace or duplicate running scheduler
        _init_scheduler(app)
        assert extensions.scheduler is first_sched
        assert len(first_sched.get_jobs()) == 1
    finally:
        if extensions.scheduler is not None and extensions.scheduler.running:
            extensions.scheduler.shutdown(wait=False)
        extensions.scheduler = prev_sched
