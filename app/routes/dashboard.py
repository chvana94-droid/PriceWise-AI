"""AI Prediction Dashboard and Historical Price Analysis routes."""

from flask import Blueprint, render_template, request

from app.services.catalog_service import (
    get_all_products_with_metrics,
    get_product_by_id,
    get_product_history_series,
)

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/dashboard")
def index():
    """AI Prediction Dashboard page (implemented in Stage 9)."""
    return render_template(
        "coming_soon.html",
        page_title="AI Prediction Dashboard",
        target_stage="Stage 9",
        description=(
            "Unified analytics view combining KPI summary cards, model comparison "
            "metrics (MAE, RMSE, MAPE), top predicted drops, and recent alerts."
        ),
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
