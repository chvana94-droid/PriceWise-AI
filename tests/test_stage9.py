"""Stage 9 tests: comparison matrix, savings calculator, price-drop calendar, and KPI dashboard."""

from app.ml.predict import generate_and_store_predictions
from app.models import ModelPerformance
from app.extensions import db
from app.routes.auth import clear_login_rate_limits


def test_compare_page_default_custom_and_validation(app, client):
    """Verify /compare supports default, 2-4 custom products, and out-of-range warnings."""
    with app.app_context():
        generate_and_store_predictions()

    default_resp = client.get("/compare")
    assert default_resp.status_code == 200
    html = default_resp.get_data(as_text=True)
    assert "Side-by-Side Product Comparison" in html
    assert "Comparing 3 products" in html
    assert "Samsung Galaxy S24 5G" in html

    four_resp = client.get("/compare?ids=1&ids=3&ids=5&ids=7")
    assert four_resp.status_code == 200
    assert "Comparing 4 products" in four_resp.get_data(as_text=True)

    too_few = client.get("/compare?ids=1")
    assert too_few.status_code == 200
    assert "Please select at least 2 products" in too_few.get_data(as_text=True)

    too_many = client.get("/compare?ids=1&ids=2&ids=3&ids=4&ids=5")
    assert too_many.status_code == 200
    assert "compare up to 4 products" in too_many.get_data(as_text=True)


def test_calculator_page_and_authenticated_wishlist_savings(app, client):
    """Verify /calculator works anonymously and summarizes logged-in wishlist savings."""
    anon_resp = client.get("/calculator")
    assert anon_resp.status_code == 200
    anon_html = anon_resp.get_data(as_text=True)
    assert "INR Savings Calculator" in anon_html
    assert "Sign in to calculate cumulative savings" in anon_html

    clear_login_rate_limits()
    client.post(
        "/auth/register",
        data={
            "name": "Riya",
            "email": "riya@example.com",
            "password": "Password123",
            "confirm_password": "Password123",
        },
    )
    client.post("/api/wishlist/toggle", json={"product_id": 1})
    client.post("/wishlist/target/1", data={"target_price_inr": "50000"})

    auth_resp = client.get("/calculator")
    assert auth_resp.status_code == 200
    auth_html = auth_resp.get_data(as_text=True)
    assert "Samsung Galaxy S24 5G" in auth_html
    assert "Target vs Current" in auth_html


def test_calendar_page_sale_anchors_and_forecast_windows(app, client):
    """Verify /calendar displays Indian sale events and 7/15/30-day ML drop windows."""
    with app.app_context():
        generate_and_store_predictions()

    resp = client.get("/calendar")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "Price Drop &amp; Sale Calendar" in html
    assert "Republic Day Sale" in html
    assert "7-Day Drop Window" in html
    assert "15-Day Drop Window" in html
    assert "30-Day Drop Window" in html
    assert "estimate, not guaranteed" in html


def test_dashboard_full_kpis_and_ml_metrics(app, client):
    """Verify /dashboard displays Stage 9 executive KPIs alongside Stage 4 ML metrics."""
    with app.app_context():
        generate_and_store_predictions()
        db.session.add(
            ModelPerformance(
                model_name="XGBoost",
                horizon_days=15,
                mae=786.17,
                rmse=1449.65,
                mape=3.02,
                train_rows=8244,
                val_rows=1764,
                test_rows=1782,
                is_best=True,
                model_version="v1.0",
            )
        )
        db.session.commit()

    resp = client.get("/dashboard")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "AI KPI Dashboard &amp; ML Model Evaluation" in html
    assert "Tracked Demo Products" in html
    assert "Good Deals Today" in html
    assert "Wait for Drop Signals" in html
    assert "Avg Forecasted Savings" in html
    assert "XGBoost" in html
