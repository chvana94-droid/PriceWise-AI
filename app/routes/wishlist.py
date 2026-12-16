"""Wishlist and product tracking routes with strict per-user ownership checks."""

from urllib.parse import urlparse
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models import PriceAlert, Product, Wishlist
from app.services.catalog_service import get_product_by_id

wishlist_bp = Blueprint("wishlist", __name__)


def _safe_back_url(fallback_endpoint="wishlist.index"):
    """Return a validated local redirect target from form `next` or referrer."""
    candidate = request.form.get("next") or ""
    if candidate:
        parsed = urlparse(candidate)
        if parsed.scheme == "" and parsed.netloc == "" and candidate.startswith("/"):
            return candidate
    return url_for(fallback_endpoint)


@wishlist_bp.route("/wishlist")
@login_required
def index():
    """Render the current user's personal wishlist with potential INR savings."""
    rows = (
        Wishlist.query.filter_by(user_id=current_user.id)
        .order_by(Wishlist.added_at.desc())
        .all()
    )
    alerts_by_pid = {
        a.product_id: a
        for a in PriceAlert.query.filter_by(user_id=current_user.id)
        .order_by(PriceAlert.created_at.desc())
        .all()
    }

    wishlist_items = []
    total_potential_savings = 0.0

    for row in rows:
        product = get_product_by_id(row.product_id)
        if not product:
            continue
        alert = alerts_by_pid.get(row.product_id)
        target_price = float(alert.target_price_inr) if alert else None

        if target_price is not None and target_price < product["current_price"]:
            item_savings = round(product["current_price"] - target_price, 2)
            savings_source = "Target vs Current"
        else:
            item_savings = float(product.get("expected_savings_inr") or 0.0)
            savings_source = "ML Forecast Est."

        total_potential_savings += item_savings
        wishlist_items.append(
            {
                "wishlist_id": row.id,
                "is_tracked": row.is_tracked,
                "added_at": row.added_at,
                "product": product,
                "target_price": target_price,
                "potential_savings_inr": item_savings,
                "savings_source": savings_source,
            }
        )

    return render_template(
        "wishlist.html",
        wishlist_items=wishlist_items,
        total_potential_savings=round(total_potential_savings, 2),
    )


@wishlist_bp.route("/wishlist/toggle/<int:product_id>", methods=["POST"])
@login_required
def toggle(product_id):
    """Non-AJAX fallback for adding or removing a product from the user's wishlist."""
    product = db.session.get(Product, product_id)
    if product is None or not product.is_active:
        abort(404)

    existing = Wishlist.query.filter_by(user_id=current_user.id, product_id=product_id).first()
    try:
        if existing:
            db.session.delete(existing)
            db.session.commit()
            flash(f"Removed '{product.name}' from your wishlist.", "info")
        else:
            db.session.add(Wishlist(user_id=current_user.id, product_id=product_id, is_tracked=True))
            db.session.commit()
            flash(f"Added '{product.name}' to your wishlist.", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Could not update wishlist. Please try again.", "danger")

    return redirect(_safe_back_url("wishlist.index"))


@wishlist_bp.route("/wishlist/track/<int:wishlist_id>", methods=["POST"])
@login_required
def toggle_track(wishlist_id):
    """Toggle tracking status on a wishlist item owned by current_user."""
    entry = Wishlist.query.filter_by(id=wishlist_id, user_id=current_user.id).first()
    if entry is None:
        abort(404)

    try:
        entry.is_tracked = not entry.is_tracked
        db.session.commit()
        state = "enabled" if entry.is_tracked else "paused"
        flash(f"Price tracking {state}.", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Could not update tracking preference.", "danger")
    return redirect(url_for("wishlist.index"))


@wishlist_bp.route("/wishlist/remove/<int:wishlist_id>", methods=["POST"])
@login_required
def remove(wishlist_id):
    """Remove a wishlist item owned by current_user."""
    entry = Wishlist.query.filter_by(id=wishlist_id, user_id=current_user.id).first()
    if entry is None:
        abort(404)

    try:
        db.session.delete(entry)
        db.session.commit()
        flash("Item removed from your wishlist.", "info")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Could not remove item from wishlist.", "danger")
    return redirect(url_for("wishlist.index"))


@wishlist_bp.route("/wishlist/target/<int:product_id>", methods=["POST"])
@login_required
def set_target(product_id):
    """Save or update a target INR price and ensure the product is tracked in wishlist."""
    product = db.session.get(Product, product_id)
    if product is None or not product.is_active:
        abort(404)

    raw_target = (request.form.get("target_price_inr") or "").strip()
    try:
        target_val = float(raw_target)
    except ValueError:
        flash("Target price must be a valid positive number in ₹.", "danger")
        return redirect(_safe_back_url("wishlist.index"))

    if target_val <= 0:
        flash("Target price must be greater than ₹0.", "danger")
        return redirect(_safe_back_url("wishlist.index"))

    try:
        wish = Wishlist.query.filter_by(user_id=current_user.id, product_id=product_id).first()
        if wish is None:
            db.session.add(Wishlist(user_id=current_user.id, product_id=product_id, is_tracked=True))
        else:
            wish.is_tracked = True

        alert = PriceAlert.query.filter_by(user_id=current_user.id, product_id=product_id).first()
        if alert is None:
            db.session.add(
                PriceAlert(
                    user_id=current_user.id,
                    product_id=product_id,
                    target_price_inr=round(target_val, 2),
                    is_active=True,
                )
            )
        else:
            alert.target_price_inr = round(target_val, 2)
            alert.is_active = True

        db.session.commit()
        flash(f"Target price saved for '{product.name}'.", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Could not save target price. Please try again.", "danger")

    return redirect(_safe_back_url("wishlist.index"))
