"""Price alerts CRUD, notification preferences, notification history, and demo simulator routes."""

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy.exc import SQLAlchemyError

from app import extensions
from app.extensions import db
from app.models import Notification, PriceAlert, Product
from app.services.alert_service import (
    evaluate_alerts_for_product,
    evaluate_all_active_alerts,
    simulate_price_change,
)
from app.services.catalog_service import get_all_products_with_metrics, get_product_by_id
from app.services.email_service import is_smtp_configured
from app.utils import format_inr

alerts_bp = Blueprint("alerts", __name__)


def _parse_positive_inr(raw_value: str) -> tuple[float | None, str | None]:
    """Parse and validate a strictly positive INR amount."""
    try:
        val = float((raw_value or "").strip())
    except ValueError:
        return None, "Price must be a valid positive number in ₹."
    if val <= 0:
        return None, "Price must be greater than ₹0."
    return round(val, 2), None


@alerts_bp.route("/alerts")
@login_required
def index():
    """Render user price alerts, preferences, notification history, and demo simulator."""
    alert_rows = (
        PriceAlert.query.filter_by(user_id=current_user.id)
        .order_by(PriceAlert.created_at.desc(), PriceAlert.id.desc())
        .all()
    )

    products = get_all_products_with_metrics()
    products_by_id = {p["id"]: p for p in products}

    enriched_alerts = []
    for alert in alert_rows:
        product = products_by_id.get(alert.product_id) or get_product_by_id(alert.product_id)
        if not product:
            continue
        enriched_alerts.append(
            {
                "alert": alert,
                "product": product,
                "is_target_met": product["current_price"] <= float(alert.target_price_inr),
            }
        )

    notifications = (
        Notification.query.filter_by(user_id=current_user.id)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .limit(50)
        .all()
    )

    scheduler_running = bool(
        extensions.scheduler is not None and getattr(extensions.scheduler, "running", False)
    )

    return render_template(
        "alerts.html",
        alerts=enriched_alerts,
        notifications=notifications,
        products=products,
        smtp_configured=is_smtp_configured(),
        scheduler_running=scheduler_running,
    )


@alerts_bp.route("/alerts/create", methods=["POST"])
@login_required
def create():
    """Create a new INR price alert (or update existing alert for the same product)."""
    try:
        product_id = int(request.form.get("product_id") or 0)
    except ValueError:
        flash("Please select a valid product.", "danger")
        return redirect(url_for("alerts.index"))

    product = db.session.get(Product, product_id)
    if product is None or not product.is_active:
        flash("Selected product was not found.", "danger")
        return redirect(url_for("alerts.index"))

    target_val, err = _parse_positive_inr(request.form.get("target_price_inr") or "")
    if err:
        flash(err, "danger")
        return redirect(url_for("alerts.index"))

    notify_target = bool(request.form.get("notify_on_target"))
    notify_drop = bool(request.form.get("notify_on_drop"))
    notify_pred = bool(request.form.get("notify_on_prediction"))

    if not (notify_target or notify_drop or notify_pred):
        flash("Please select at least one notification trigger type.", "warning")
        return redirect(url_for("alerts.index"))

    try:
        existing = PriceAlert.query.filter_by(
            user_id=current_user.id, product_id=product_id
        ).first()
        if existing is not None:
            existing.target_price_inr = target_val
            existing.notify_on_target = notify_target
            existing.notify_on_drop = notify_drop
            existing.notify_on_prediction = notify_pred
            existing.is_active = True
            db.session.commit()
            flash(
                f"Updated existing price alert for '{product.name}' (Target: {format_inr(target_val)}).",
                "success",
            )
        else:
            alert = PriceAlert(
                user_id=current_user.id,
                product_id=product_id,
                target_price_inr=target_val,
                notify_on_target=notify_target,
                notify_on_drop=notify_drop,
                notify_on_prediction=notify_pred,
                is_active=True,
            )
            db.session.add(alert)
            db.session.commit()
            flash(
                f"Price alert created for '{product.name}' at {format_inr(target_val)}.",
                "success",
            )
    except SQLAlchemyError:
        db.session.rollback()
        flash("Could not save price alert due to a database error.", "danger")

    return redirect(url_for("alerts.index"))


@alerts_bp.route("/alerts/<int:alert_id>/edit", methods=["POST"])
@login_required
def edit(alert_id):
    """Edit an existing price alert owned by current_user."""
    alert = PriceAlert.query.filter_by(id=alert_id, user_id=current_user.id).first()
    if alert is None:
        abort(404)

    target_val, err = _parse_positive_inr(request.form.get("target_price_inr") or "")
    if err:
        flash(err, "danger")
        return redirect(url_for("alerts.index"))

    notify_target = bool(request.form.get("notify_on_target"))
    notify_drop = bool(request.form.get("notify_on_drop"))
    notify_pred = bool(request.form.get("notify_on_prediction"))

    if not (notify_target or notify_drop or notify_pred):
        flash("Keep at least one notification trigger selected.", "warning")
        return redirect(url_for("alerts.index"))

    try:
        alert.target_price_inr = target_val
        alert.notify_on_target = notify_target
        alert.notify_on_drop = notify_drop
        alert.notify_on_prediction = notify_pred
        db.session.commit()
        flash(f"Updated alert for '{alert.product.name}' ({format_inr(target_val)}).", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Could not update alert due to a database error.", "danger")

    return redirect(url_for("alerts.index"))


@alerts_bp.route("/alerts/<int:alert_id>/toggle", methods=["POST"])
@login_required
def toggle(alert_id):
    """Enable or disable a price alert owned by current_user."""
    alert = PriceAlert.query.filter_by(id=alert_id, user_id=current_user.id).first()
    if alert is None:
        abort(404)

    try:
        alert.is_active = not alert.is_active
        db.session.commit()
        state = "enabled" if alert.is_active else "paused"
        flash(f"Alert for '{alert.product.name}' {state}.", "info")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Could not toggle alert status.", "danger")

    return redirect(url_for("alerts.index"))


@alerts_bp.route("/alerts/<int:alert_id>/delete", methods=["POST"])
@login_required
def delete(alert_id):
    """Delete a price alert owned by current_user."""
    alert = PriceAlert.query.filter_by(id=alert_id, user_id=current_user.id).first()
    if alert is None:
        abort(404)

    try:
        name = alert.product.name
        db.session.delete(alert)
        db.session.commit()
        flash(f"Deleted alert for '{name}'.", "info")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Could not delete alert.", "danger")

    return redirect(url_for("alerts.index"))


@alerts_bp.route("/alerts/preferences", methods=["POST"])
@login_required
def update_preferences():
    """Toggle global email notification preference for current_user."""
    enabled = bool(request.form.get("email_notifications_enabled"))
    try:
        current_user.email_notifications_enabled = enabled
        db.session.commit()
        status_label = "enabled" if enabled else "paused"
        flash(f"Global email notifications {status_label}.", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Could not save notification preferences.", "danger")

    return redirect(url_for("alerts.index"))


@alerts_bp.route("/alerts/simulate", methods=["POST"])
@login_required
def simulate():
    """Simulate a demo price change, refresh forecasts, and evaluate matching alerts."""
    try:
        product_id = int(request.form.get("product_id") or 0)
    except ValueError:
        flash("Select a valid product to simulate.", "danger")
        return redirect(url_for("alerts.index"))

    new_price, err = _parse_positive_inr(request.form.get("new_price_inr") or "")
    if err:
        flash(err, "danger")
        return redirect(url_for("alerts.index"))

    try:
        result = simulate_price_change(product_id=product_id, new_price_inr=new_price)
        summary = result["alert_summary"]
        flash(
            f"Simulated demo price update for '{result['product_name']}' "
            f"({format_inr(result['old_price_inr'])} → {format_inr(result['new_price_inr'])} on {result['date']}). "
            f"Alerts checked: {summary['checked']} | Sent: {summary['SENT']}, "
            f"Skipped: {summary['SKIPPED']}, Failed: {summary['FAILED']}.",
            "success",
        )
    except ValueError as exc:
        flash(str(exc), "danger")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Database error while simulating price update.", "danger")

    return redirect(url_for("alerts.index"))


@alerts_bp.route("/alerts/check-now", methods=["POST"])
@login_required
def check_now():
    """Run on-demand alert evaluation for the current user's active alerts."""
    user_product_ids = {
        a.product_id
        for a in PriceAlert.query.filter_by(user_id=current_user.id, is_active=True).all()
    }
    totals = {"checked": 0, "SENT": 0, "FAILED": 0, "SKIPPED": 0}
    for pid in sorted(user_product_ids):
        res = evaluate_alerts_for_product(pid)
        for key in totals:
            totals[key] += res.get(key, 0)

    flash(
        f"Alert check completed: {totals['checked']} alert(s) evaluated | "
        f"Sent: {totals['SENT']}, Skipped: {totals['SKIPPED']}, Failed: {totals['FAILED']}.",
        "info",
    )
    return redirect(url_for("alerts.index"))
