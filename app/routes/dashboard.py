"""AI Prediction Dashboard and Historical Price Analysis routes."""

from collections import Counter
import json
from pathlib import Path
from flask import Blueprint, render_template, request
from flask_login import current_user

from app.models import ModelPerformance, Notification, PriceAlert, PriceHistory, Wishlist
from app.services.catalog_service import (
    get_all_products_with_metrics,
    get_product_by_id,
    get_product_history_series,
)

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/dashboard")
def index():
    """Render full AI KPI Dashboard + ML model evaluation & comparison view."""
    rows = (
        ModelPerformance.query.order_by(
            ModelPerformance.horizon_days.asc(), ModelPerformance.rmse.asc()
        ).all()
    )
    meta_path = Path(__file__).resolve().parent.parent / "ml" / "saved_models" / "metadata.json"
    metadata = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.is_file() else {}

    best_rows = [r for r in rows if r.is_best]
    lstm_status = metadata.get("lstm_status", "Not available (TensorFlow not installed)")
    feature_importances = metadata.get("feature_importances", {}).get("15", [])
    products = get_all_products_with_metrics()

    # Stage 9 KPI & market summary metrics
    total_products = len(products)
    total_history_rows = PriceHistory.query.count()
    rec_counts = Counter(
        p["recommendation"]["label"]
        for p in products
        if p.get("recommendation")
    )
    avg_expected_savings = (
        round(sum(float(p.get("expected_savings_inr") or 0.0) for p in products) / total_products, 2)
        if total_products
        else 0.0
    )
    top_forecast_drops = sorted(
        [p for p in products if p.get("expected_drop_pct", 0) > 0],
        key=lambda p: (-p["expected_drop_pct"], -p["expected_savings_inr"]),
    )[:5]

    user_kpis = None
    if current_user.is_authenticated:
        user_kpis = {
            "wishlist_count": Wishlist.query.filter_by(user_id=current_user.id).count(),
            "active_alerts": PriceAlert.query.filter_by(user_id=current_user.id, is_active=True).count(),
            "sent_notifications": Notification.query.filter_by(
                user_id=current_user.id, status="SENT"
            ).count(),
        }

    kpis = {
        "total_products": total_products,
        "total_history_rows": total_history_rows,
        "good_deals": rec_counts.get("GOOD DEAL", 0),
        "wait_drops": rec_counts.get("WAIT FOR PRICE DROP", 0),
        "buy_now": rec_counts.get("BUY NOW", 0),
        "may_increase": rec_counts.get("PRICE MAY INCREASE", 0),
        "avg_expected_savings": avg_expected_savings,
    }

    return render_template(
        "dashboard.html",
        performance_rows=rows,
        best_rows=best_rows,
        metadata=metadata,
        lstm_status=lstm_status,
        feature_importances=feature_importances,
        products=products,
        kpis=kpis,
        top_forecast_drops=top_forecast_drops,
        user_kpis=user_kpis,
    )


@dashboard_bp.route("/history")
def history():
    """Historical Price Analysis page backed by 730-day PriceHistory data."""
    products = get_all_products_with_metrics()
    if not products:
        return render_template(
            "history.html",
            products=[],
            selected_product=None,
            history_data=None,
            selected_range="90D",
        )

    selected_id = request.args.get("product_id", type=int) or products[0]["id"]
    selected_range = request.args.get("range", "90D").strip().upper()
    if selected_range not in {"7D", "30D", "90D", "6M", "1Y", "ALL"}:
        selected_range = "90D"

    selected_product = get_product_by_id(selected_id) or products[0]
    history_data, _ = get_product_history_series(selected_product["id"], range_key=selected_range)

    return render_template(
        "history.html",
        products=products,
        selected_product=selected_product,
        history_data=history_data,
        selected_range=selected_range,
    )
