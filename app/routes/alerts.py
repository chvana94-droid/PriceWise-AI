"""Price alerts and notification history routes (implemented in Stage 8)."""

from flask import Blueprint, render_template

alerts_bp = Blueprint("alerts", __name__)


@alerts_bp.route("/alerts")
def index():
    """Price Alerts and Notification History page (implemented in Stage 8)."""
    return render_template(
        "coming_soon.html",
        page_title="My Price Alerts",
        target_stage="Stage 8",
        description=(
            "Create and toggle INR price alerts (target reached, actual drop, "
            "or ML forecast drop) and inspect email notification history."
        ),
    )
