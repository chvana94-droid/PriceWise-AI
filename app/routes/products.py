"""Product catalogue, product detail, and comparison routes."""

from flask import Blueprint, render_template, request

products_bp = Blueprint("products", __name__)


@products_bp.route("/catalogue")
def catalogue():
    """Product Catalogue page (implemented in Stage 2)."""
    search_query = request.args.get("q", "").strip()
    return render_template(
        "coming_soon.html",
        page_title="Product Catalogue",
        target_stage="Stage 2",
        description=(
            "Browse 18 demo products across 15 e-commerce categories with live search, "
            "brand/category/INR price filters, and smart sorting."
            + (f" (Search query received: '{search_query}')" if search_query else "")
        ),
    )


@products_bp.route("/products/<int:product_id>")
def detail(product_id):
    """Product Detail page (implemented in Stage 2)."""
    return render_template(
        "coming_soon.html",
        page_title=f"Product Details (#{product_id})",
        target_stage="Stage 2",
        description=(
            "Detailed INR pricing statistics, interactive historical & ML forecast "
            "charts, smart buying recommendation, and price-alert setup."
        ),
    )


@products_bp.route("/compare")
def compare():
    """Product Comparison page (implemented in Stage 9)."""
    return render_template(
        "coming_soon.html",
        page_title="Product Comparison",
        target_stage="Stage 9",
        description=(
            "Compare 2 to 4 products side by side across current INR price, "
            "historical minimum/average, 7/15/30-day ML forecasts, and recommendations."
        ),
    )
