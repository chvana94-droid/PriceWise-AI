"""Main routes for Home, About, Price Drop Calendar, and Savings Calculator."""

from datetime import date
from flask import Blueprint, render_template
from flask_login import current_user

from app.models import PriceAlert, Wishlist
from app.services.catalog_service import (
    get_all_products_with_metrics,
    get_best_deals,
    get_likely_cheaper_products,
    get_product_by_id,
)

main_bp = Blueprint("main", __name__)

SALE_EVENTS = [
    (1, 23, "Republic Day Sale", "Major discounts on smartphones, laptops, and appliances."),
    (5, 14, "Summer Sale", "Mid-year deals across electronics, fashion, and home cooling."),
    (8, 13, "Independence Day Sale", "Freedom festive offers on tech, audio, and wearables."),
    (10, 8, "Festive Big Billion / Great Indian Festival", "Peak annual festive discounts across all 15 categories."),
    (11, 2, "Diwali Sale Window", "Festive clearance and bank-offer price drops."),
    (11, 27, "Late-November Cyber Sale", "Tech, gaming, and accessory markdown window."),
    (12, 27, "Year-End Clearance", "Inventory reset discounts before the new year."),
]


def _upcoming_sale_events(ref_date: date | None = None) -> list[dict]:
    """Return Indian e-commerce sale windows sorted by days until next occurrence."""
    today = ref_date or date.today()
    events = []
    for month, day, title, desc in SALE_EVENTS:
        candidate = date(today.year, month, day)
        if candidate < today:
            candidate = date(today.year + 1, month, day)
        days_away = (candidate - today).days
        events.append(
            {
                "title": title,
                "description": desc,
                "date_str": candidate.strftime("%d %b %Y"),
                "days_away": days_away,
                "is_soon": days_away <= 30,
            }
        )
    events.sort(key=lambda item: item["days_away"])
    return events


@main_bp.route("/")
def home():
    """Render the PriceWise AI home page with live deals and recommendation previews."""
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

    best_deals = get_best_deals(limit=3)
    likely_cheaper = get_likely_cheaper_products(limit=3)
    preview_deals = best_deals if best_deals else [
        p for p in (get_product_by_id(pid) for pid in (1, 3, 5)) if p is not None
    ]

    return render_template(
        "home.html",
        preview_categories=preview_categories,
        preview_deals=preview_deals,
        likely_cheaper=likely_cheaper,
    )


@main_bp.route("/about")
def about():
    """Render the About Project page with architecture, ML workflow, and honesty notes."""
    return render_template("about.html")


@main_bp.route("/calendar")
def calendar():
    """Price Drop Calendar showing upcoming Indian sale windows and ML forecast drop windows."""
    products = get_all_products_with_metrics()
    windows = {7: [], 15: [], 30: []}
    all_forecast_drops = []

    for p in products:
        if not p.get("has_predictions"):
            continue
        best_h = p.get("best_forecast_horizon")
        best_f = p["forecasts"].get(best_h) if best_h else None
        if best_h in windows and p["expected_drop_pct"] > 0 and best_f:
            entry = {
                "product": p,
                "horizon_days": best_h,
                "target_date": best_f["target_date"],
                "predicted_price_inr": best_f["predicted_price_inr"],
                "expected_drop_pct": p["expected_drop_pct"],
                "expected_savings_inr": p["expected_savings_inr"],
                "confidence_level": p["confidence_level"],
            }
            windows[best_h].append(entry)
            all_forecast_drops.append(entry)

    for h in windows:
        windows[h].sort(key=lambda x: (-x["expected_drop_pct"], -x["expected_savings_inr"]))
    all_forecast_drops.sort(key=lambda x: (x["horizon_days"], -x["expected_drop_pct"]))

    return render_template(
        "calendar.html",
        sale_events=_upcoming_sale_events(),
        windows=windows,
        all_forecast_drops=all_forecast_drops,
    )


@main_bp.route("/calculator")
def calculator():
    """Interactive INR Savings Calculator and authenticated wishlist target-savings summary."""
    products = get_all_products_with_metrics()
    wishlist_rows = []
    total_wishlist_savings = 0.0

    if current_user.is_authenticated:
        by_id = {p["id"]: p for p in products}
        alerts_by_pid = {
            a.product_id: a
            for a in PriceAlert.query.filter_by(user_id=current_user.id).all()
        }
        w_items = Wishlist.query.filter_by(user_id=current_user.id).all()
        for w in w_items:
            p = by_id.get(w.product_id)
            if not p:
                continue
            alert = alerts_by_pid.get(w.product_id)
            target_p = float(alert.target_price_inr) if alert else None
            if target_p is not None and target_p < p["current_price"]:
                savings = round(p["current_price"] - target_p, 2)
                source = "Target vs Current"
            else:
                savings = float(p.get("expected_savings_inr") or 0.0)
                source = "ML Forecast Est."
            total_wishlist_savings += savings
            wishlist_rows.append(
                {
                    "product": p,
                    "target_price": target_p,
                    "savings_inr": savings,
                    "source": source,
                }
            )

    return render_template(
        "calculator.html",
        products=products,
        wishlist_rows=wishlist_rows,
        total_wishlist_savings=round(total_wishlist_savings, 2),
    )
