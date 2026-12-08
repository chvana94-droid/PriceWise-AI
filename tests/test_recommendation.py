"""Stage 6 tests: unit tests for every recommendation rule branch and UI/API integration."""

from app.ml.predict import generate_and_store_predictions
from app.services.catalog_service import get_best_deals, get_likely_cheaper_products
from app.services.recommendation import DISCLAIMER_TEXT, evaluate_recommendation


def test_rule_price_may_increase():
    """Rule 1: >= 3% forecasted rise with Medium/High confidence triggers PRICE MAY INCREASE."""
    rec = evaluate_recommendation(
        current_price=50000,
        hist_min=42000,
        hist_avg=49000,
        pred_7d=50500,
        pred_15d=51200,
        pred_30d=52000,  # +4.0%
        confidence_level="Medium",
        trend_7d_pct=1.2,
        trend_30d_pct=2.5,
    )
    assert rec["label"] == "PRICE MAY INCREASE"
    assert rec["badge_class"] == "badge-up"
    assert any("Rule 1 matched" in r for r in rec["triggered_rules"])
    assert rec["disclaimer"] == DISCLAIMER_TEXT


def test_rule_wait_for_price_drop():
    """Rule 2: >= 4% forecasted drop with Medium/High confidence triggers WAIT FOR PRICE DROP."""
    rec = evaluate_recommendation(
        current_price=50000,
        hist_min=44000,
        hist_avg=49500,
        pred_7d=49000,
        pred_15d=47500,  # -5.0%
        pred_30d=48500,
        confidence_level="High",
        trend_7d_pct=-1.5,
        trend_30d_pct=-2.8,
    )
    assert rec["label"] == "WAIT FOR PRICE DROP"
    assert rec["badge_class"] == "badge-drop"
    assert rec["expected_savings_inr"] == 2500.0
    assert any("Rule 2 matched" in r for r in rec["triggered_rules"])


def test_rule_good_deal_near_min_and_below_avg():
    """Rule 3: within 5% of hist_min OR >= 10% below hist_avg triggers GOOD DEAL."""
    near_min = evaluate_recommendation(
        current_price=41500,
        hist_min=40000,  # +3.75% above min
        hist_avg=44000,
        pred_7d=41600,
        pred_15d=41700,
        pred_30d=41900,
        confidence_level="Medium",
    )
    assert near_min["label"] == "GOOD DEAL"
    assert near_min["badge_class"] == "badge-good"
    assert any("Rule 3a matched" in r for r in near_min["triggered_rules"])

    below_avg = evaluate_recommendation(
        current_price=44000,
        hist_min=38000,  # +15.8% above min (3a doesn't trigger)
        hist_avg=50000,  # 12% below avg (3b triggers)
        pred_7d=44100,
        pred_15d=44200,
        pred_30d=44500,
        confidence_level="High",
    )
    assert below_avg["label"] == "GOOD DEAL"
    assert below_avg["expected_savings_inr"] == 6000.0
    assert any("Rule 3b matched" in r for r in below_avg["triggered_rules"])


def test_rule_buy_now_when_stable():
    """Rule 4: small forecast change and not near min/below avg triggers BUY NOW."""
    rec = evaluate_recommendation(
        current_price=50000,
        hist_min=42000,
        hist_avg=51000,
        pred_7d=49800,
        pred_15d=49500,  # -1.0%
        pred_30d=50400,  # +0.8%
        confidence_level="High",
    )
    assert rec["label"] == "BUY NOW"
    assert rec["badge_class"] == "badge-ml"
    assert any("Rule 4 matched" in r for r in rec["triggered_rules"])


def test_low_confidence_and_missing_predictions_soften_wording():
    """Rule 5: Low confidence blocks WAIT/INCREASE and appends uncertainty wording."""
    low_conf = evaluate_recommendation(
        current_price=50000,
        hist_min=42000,
        hist_avg=50500,
        pred_7d=46000,
        pred_15d=45000,  # -10%, but Low confidence!
        pred_30d=47000,
        confidence_level="Low",
    )
    assert low_conf["label"] == "BUY NOW"
    assert "Forecast uncertain — consider tracking this product" in low_conf["explanation"]
    assert any("Rule 5 notice" in r for r in low_conf["triggered_rules"])

    missing_preds = evaluate_recommendation(
        current_price=50000,
        hist_min=42000,
        hist_avg=50500,
        pred_7d=None,
        pred_15d=None,
        pred_30d=None,
        confidence_level="High",
    )
    assert missing_preds["label"] == "BUY NOW"
    assert missing_preds["confidence_level"] == "Low"
    assert "Forecast uncertain — consider tracking this product" in missing_preds["explanation"]


def test_recommendation_ui_and_deal_helpers(app, client):
    """Verify recommendation chips, Why panel, API field, and deal helpers work end-to-end."""
    with app.app_context():
        generate_and_store_predictions()
        deals = get_best_deals(limit=4)
        cheaper = get_likely_cheaper_products(limit=4)
        assert len(deals) == 4
        assert len(cheaper) == 4

    detail_html = client.get("/products/1").get_data(as_text=True)
    assert "Smart Buying Recommendation" in detail_html
    assert "Why this recommendation?" in detail_html
    assert DISCLAIMER_TEXT in detail_html

    api_forecast = client.get("/api/products/1/forecast").get_json()
    assert "recommendation" in api_forecast
    assert api_forecast["recommendation"]["label"] in {
        "BUY NOW",
        "WAIT FOR PRICE DROP",
        "GOOD DEAL",
        "PRICE MAY INCREASE",
    }

    home_html = client.get("/").get_data(as_text=True)
    assert "Featured Smart Deals" in home_html
    assert "Products Forecasted to Drop" in home_html
