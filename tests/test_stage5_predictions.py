"""Stage 5 tests: 7/15/30-day predictions, fallback estimates, forecast API, and drop sort."""

from datetime import date

from app.extensions import db
from app.ml.predict import generate_and_store_predictions, predict_for_product
from app.models import Prediction, PriceHistory, Product


def test_generate_and_store_predictions_populates_db(app):
    """generate_and_store_predictions saves positive 7/15/30 INR forecasts per product."""
    with app.app_context():
        summary = generate_and_store_predictions()
        assert summary["products"] == 18
        assert summary["predictions_saved"] == 54
        assert summary["fallback_count"] == 0

        preds = Prediction.query.filter_by(product_id=1).order_by(Prediction.horizon_days).all()
        assert [p.horizon_days for p in preds] == [7, 15, 30]
        for p in preds:
            assert p.predicted_price_inr > 0
            assert p.lower_bound_inr <= p.predicted_price_inr <= p.upper_bound_inr


def test_prediction_fallback_when_models_missing_or_short_history(app, tmp_path):
    """Missing saved models or insufficient history must fall back safely without crashing."""
    with app.app_context():
        product = db.session.get(Product, 1)
        history = PriceHistory.query.filter_by(product_id=1).order_by(PriceHistory.date).all()

        # Case 1: Empty models directory -> moving-average fallback
        fb_missing = predict_for_product(product, history, models_dir=tmp_path)
        assert len(fb_missing) == 3
        assert all(item["is_fallback"] and item["confidence_level"] == "Low" for item in fb_missing)
        assert all(item["predicted_price_inr"] > 0 for item in fb_missing)

        # Case 2: Short history (< 31 days) -> moving-average fallback
        fb_short = predict_for_product(product, history[-10:])
        assert len(fb_short) == 3
        assert all(item["is_fallback"] and item["model_name"] == "Fallback Moving Average" for item in fb_short)


def test_forecast_api_and_detail_page_render(app, client):
    """Verify /api/products/<id>/forecast and /products/<id> forecast card rendering."""
    with app.app_context():
        generate_and_store_predictions()

    api_resp = client.get("/api/products/1/forecast?test_horizon=15")
    assert api_resp.status_code == 200
    payload = api_resp.get_json()
    assert payload["currency"] == "INR"
    assert len(payload["forecasts"]) == 3
    assert len(payload["forecast_series"]["dates"]) == 4
    assert "ML Forecast" in payload["disclaimer"]
    assert payload["test_evaluation"]["horizon_days"] == 15

    bad_horizon = client.get("/api/products/1/forecast?test_horizon=99")
    assert bad_horizon.status_code == 400

    missing = client.get("/api/products/999/forecast")
    assert missing.status_code == 404

    detail_html = client.get("/products/1").get_data(as_text=True)
    assert "ML Price Forecast (7 / 15 / 30 Days)" in detail_html
    assert "ML Forecast — estimate, not guaranteed" in detail_html
    assert "Actual vs Predicted (Untouched Test Period)" in detail_html


def test_catalogue_predicted_drop_sort(app, client):
    """Verify sort=predicted_drop_desc orders products by descending expected_drop_pct."""
    with app.app_context():
        generate_and_store_predictions()

    resp = client.get("/api/products?sort=predicted_drop_desc&per_page=18")
    assert resp.status_code == 200
    products = resp.get_json()["products"]
    drops = [p["expected_drop_pct"] for p in products]
    assert drops == sorted(drops, reverse=True)
