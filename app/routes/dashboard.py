"""AI Prediction Dashboard and Historical Price Analysis routes."""

from flask import Blueprint, render_template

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
    """Historical Price Analysis page (implemented in Stage 3)."""
    return render_template(
        "coming_soon.html",
        page_title="Historical Price Analysis",
        target_stage="Stage 3",
        description=(
            "Explore 730 days of synthetic demonstration price history per product "
            "with interactive range filters, volatility stats, and seasonal averages."
        ),
    )
