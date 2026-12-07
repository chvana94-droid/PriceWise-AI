"""Wishlist and product tracking routes (implemented in Stage 7)."""

from flask import Blueprint, render_template

wishlist_bp = Blueprint("wishlist", __name__)


@wishlist_bp.route("/wishlist")
def index():
    """Wishlist page (implemented in Stage 7)."""
    return render_template(
        "coming_soon.html",
        page_title="My Wishlist",
        target_stage="Stage 7",
        description=(
            "View your saved products, set INR target prices, and monitor "
            "total potential savings."
        ),
    )
