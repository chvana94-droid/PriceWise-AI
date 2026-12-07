"""Main routes for Home, About, Price Drop Calendar, and Savings Calculator."""

from flask import Blueprint, render_template

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def home():
    """Render the PriceWise AI home page."""
    # Static preview cards for Stage 1 layout (replaced by live DB products in Stage 2/3)
    preview_categories = [
        {"name": "Smartphones", "icon": "bi-phone", "count": "2 demo items"},
        {"name": "Laptops", "icon": "bi-laptop", "count": "2 demo items"},
        {"name": "Headphones", "icon": "bi-headphones", "count": "1 demo item"},
        {"name": "Smartwatches", "icon": "bi-smartwatch", "count": "1 demo item"},
        {"name": "Televisions", "icon": "bi-tv", "count": "1 demo item"},
        {"name": "Home Appliances", "icon": "bi-house-gear", "count": "1 demo item"},
        {"name": "Women's Dresses", "icon": "bi-bag-heart", "count": "1 demo item"},
        {"name": "Gaming", "icon": "bi-controller", "count": "1 demo item"},
    ]
    preview_deals = [
        {
            "id": 1,
            "brand": "OnePlus",
            "name": "OnePlus 12R 5G (Demo Preview)",
            "category": "Smartphones",
            "current_price": 39999,
            "previous_price": 44999,
            "discount_pct": 11,
            "forecast_text": "Estimated 5.8% drop window",
            "forecast_direction": "down",
            "recommendation": "WAIT FOR PRICE DROP",
            "badge_class": "badge-drop",
        },
        {
            "id": 2,
            "brand": "Lenovo",
            "name": "Lenovo IdeaPad Slim 5 (Demo Preview)",
            "category": "Laptops",
            "current_price": 56990,
            "previous_price": 67990,
            "discount_pct": 16,
            "forecast_text": "Near historical low",
            "forecast_direction": "good",
            "recommendation": "GOOD DEAL",
            "badge_class": "badge-good",
        },
        {
            "id": 3,
            "brand": "Sony",
            "name": "Sony WH-1000XM5 Wireless (Demo Preview)",
            "category": "Headphones",
            "current_price": 26990,
            "previous_price": 29990,
            "discount_pct": 10,
            "forecast_text": "May increase ~3.4%",
            "forecast_direction": "up",
            "recommendation": "PRICE MAY INCREASE",
            "badge_class": "badge-up",
        },
    ]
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
