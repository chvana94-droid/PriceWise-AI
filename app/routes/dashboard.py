"""AI Prediction Dashboard and Historical Price Analysis routes."""

import json
from pathlib import Path
from flask import Blueprint, render_template, request

from app.models import ModelPerformance
from app.services.catalog_service import (
    get_all_products_with_metrics,
    get_product_by_id,
    get_product_history_series,
)

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/dashboard")
def index():
    """Render ML model evaluation & comparison view (expanded with full KPIs in Stage 9)."""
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

    return render_template(
        "dashboard.html",
        performance_rows=rows,
        best_rows=best_rows,
        metadata=metadata,
        lstm_status=lstm_status,
        feature_importances=feature_importances,
        products=products,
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
