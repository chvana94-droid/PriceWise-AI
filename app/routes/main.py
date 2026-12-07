"""Main routes for Home, About, Price Drop Calendar, and Savings Calculator."""

from flask import Blueprint, render_template

from app.services.catalog_service import get_product_by_id

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def home():
    """Render the PriceWise AI home page with live Stage 2 catalogue previews."""
    preview_categories = [
        {"name": "Smartphones", "icon": "bi-phone", "count": "2 demo items"},
        {"name": "Laptops", "icon": "bi-laptop", "count": "2 demo items"},
        {"name": "Headphones", "icon": "bi-headphones", "count": "2 demo items"},
        {"name": "Smartwatches", "icon": "bi-smartwatch", "count": "1 demo item"},
        {"name": "Televisions", "icon": "bi-tv", "count": "1 demo item"},
        {"name": "Home Appliances", "icon": "bi-house-gear", "count": "1 demo item"},
        {"name": "Women's Dresses", "icon": "bi-bag-heart", "count": "1 demo item"},
        {"name": "Gaming", "icon": "bi-controller", "count": "1 demo item"},
    ]

    # Feature 3 diverse products directly from the Stage 2 catalogue
    featured_ids = [1, 3, 5]
    preview_deals = [p for p in (get_product_by_id(pid) for pid in featured_ids) if p is not None]

    return render_template(
        "home.html",
        preview_categories=preview_categories,
        preview_deals=preview_deals,
    )


@main_bp.route("/about")
def about():
    """Render the About Project page with architecture, ML workflow, and honesty notes."""
    return render_template("about.html")


@main_bp.route("/calendar")
def calendar():
    """Price Drop Calendar page (scheduled for Stage 9)."""
    return render_template(
        "coming_soon.html",
        page_title="Price Drop Calendar",
        target_stage="Stage 9",
        description=(
            "This page will display estimated upcoming price-drop forecast windows "
            "derived from our 7, 15, and 30-day Machine Learning predictions."
        ),
    )


@main_bp.route("/calculator")
def calculator():
    """Savings Calculator page (scheduled for Stage 9)."""
    return render_template(
        "coming_soon.html",
        page_title="Savings Calculator",
        target_stage="Stage 9",
        description=(
            "Calculate instant INR savings, discount percentages, and your total "
            "wishlist target savings once the catalogue and wishlist are active."
        ),
    )
