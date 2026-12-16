"""Price alert evaluation, deduplication, notification logging, and demo price simulator."""

from datetime import date, datetime, timedelta, timezone
import logging

from app.extensions import db
from app.ml.predict import predict_for_product
from app.models import Notification, Prediction, PriceAlert, PriceHistory, Product, User
from app.services.catalog_service import get_product_by_id
from app.services.email_service import (
    build_notification_content,
    is_smtp_configured,
    send_email,
)
from app.utils import format_inr

logger = logging.getLogger(__name__)

ACTUAL_DROP_MIN_PCT = 1.0
ACTUAL_DROP_MIN_INR = 100.0
PREDICTED_DROP_MIN_PCT = 4.0
ALLOWED_CONFIDENCE_FOR_ALERT = {"Medium", "High"}


def _record_notification(
    user_id: int,
    product_id: int,
    alert_id: int,
    notif_type: str,
    subject: str,
    message: str,
    old_price: float | None,
    new_price: float | None,
    dedupe_key: str,
    status: str,
    error_message: str | None = None,
) -> Notification:
    """Persist a Notification row safely without violating dedupe_key uniqueness."""
    existing = Notification.query.filter_by(dedupe_key=dedupe_key).first()
    if existing is not None:
        return existing

    row = Notification(
        user_id=user_id,
        product_id=product_id,
        alert_id=alert_id,
        type=notif_type,
        subject=subject[:255],
        message=message,
        old_price_inr=old_price,
        new_price_inr=new_price,
        dedupe_key=dedupe_key[:255],
        status=status,
        error_message=error_message,
    )
    db.session.add(row)
    return row


def _dispatch_alert_notification(
    alert: PriceAlert,
    user: User,
    product_view: dict,
    notif_type: str,
    old_price: float,
    new_price: float,
    ref_date: str,
    prev_last_notified: float | None = None,
    forecast_horizon: int | None = None,
    confidence_level: str | None = None,
) -> str:
    """Evaluate dedupe rules, send email when eligible, and log SENT/FAILED/SKIPPED."""
    base_key = (
        f"u{user.id}:p{product_view['id']}:a{alert.id}:{notif_type}:{ref_date}:{new_price:.2f}"
    )

    # 1. Exact dedupe key already processed (SENT or SKIPPED)
    existing = Notification.query.filter_by(dedupe_key=base_key).first()
    if existing is not None:
        return "DUPLICATE"

    content = build_notification_content(
        notif_type=notif_type,
        user_name=user.name,
        product=product_view,
        old_price=old_price,
        new_price=new_price,
        target_price=alert.target_price_inr,
        forecast_horizon=forecast_horizon,
        confidence_level=confidence_level,
    )

    # 2. Prevent repeat alerts unless price dropped lower than last_notified_price
    if (
        notif_type in ("TARGET_REACHED", "ACTUAL_DROP")
        and prev_last_notified is not None
        and new_price >= float(prev_last_notified)
    ):
        suppressed_key = f"{base_key}:suppressed"
        if Notification.query.filter_by(dedupe_key=suppressed_key).first() is None:
            _record_notification(
                user_id=user.id,
                product_id=product_view["id"],
                alert_id=alert.id,
                notif_type=notif_type,
                subject=content["subject"],
                message=content["text_body"],
                old_price=old_price,
                new_price=new_price,
                dedupe_key=suppressed_key,
                status="SKIPPED",
                error_message=(
                    f"Duplicate alert prevented: {format_inr(new_price)} is not lower than "
                    f"last notified price {format_inr(prev_last_notified)}."
                ),
            )
            db.session.commit()
        return "SKIPPED"

    # 3. Respect user global notification preference
    if not user.email_notifications_enabled:
        _record_notification(
            user_id=user.id,
            product_id=product_view["id"],
            alert_id=alert.id,
            notif_type=notif_type,
            subject=content["subject"],
            message=content["text_body"],
            old_price=old_price,
            new_price=new_price,
            dedupe_key=base_key,
            status="SKIPPED",
            error_message="User disabled email notifications in profile settings.",
        )
        db.session.commit()
        return "SKIPPED"

    # 4. Graceful handling when SMTP is not configured (unless running log-only backend)
    from flask import current_app

    mail_backend = (current_app.config.get("MAIL_BACKEND") or "smtp").lower()
    if mail_backend != "log" and not is_smtp_configured(current_app.config):
        _record_notification(
            user_id=user.id,
            product_id=product_view["id"],
            alert_id=alert.id,
            notif_type=notif_type,
            subject=content["subject"],
            message=content["text_body"],
            old_price=old_price,
            new_price=new_price,
            dedupe_key=base_key,
            status="SKIPPED",
            error_message="SMTP credentials not configured; email delivery skipped.",
        )
        db.session.commit()
        return "SKIPPED"

    # 5. Attempt SMTP / log delivery
    ok, err_msg = send_email(
        recipient_email=user.email,
        subject=content["subject"],
        text_body=content["text_body"],
        html_body=content["html_body"],
    )

    if ok:
        _record_notification(
            user_id=user.id,
            product_id=product_view["id"],
            alert_id=alert.id,
            notif_type=notif_type,
            subject=content["subject"],
            message=content["text_body"],
            old_price=old_price,
            new_price=new_price,
            dedupe_key=base_key,
            status="SENT",
            error_message=None,
        )
        if notif_type in ("TARGET_REACHED", "ACTUAL_DROP"):
            alert.last_notified_price = float(new_price)
        db.session.commit()
        return "SENT"

    _record_notification(
        user_id=user.id,
        product_id=product_view["id"],
        alert_id=alert.id,
        notif_type=notif_type,
        subject=content["subject"],
        message=content["text_body"],
        old_price=old_price,
        new_price=new_price,
        dedupe_key=base_key,
        status="FAILED",
        error_message=err_msg,
    )
    db.session.commit()
    return "FAILED"


def evaluate_alerts_for_product(product_id: int) -> dict:
    """Check all active PriceAlerts for one product and return status counts."""
    counts = {"checked": 0, "SENT": 0, "FAILED": 0, "SKIPPED": 0, "DUPLICATE": 0}
    product_view = get_product_by_id(product_id)
    if product_view is None or product_view["current_price"] <= 0:
        return counts

    alerts = (
        PriceAlert.query.filter_by(product_id=product_id, is_active=True)
        .order_by(PriceAlert.id.asc())
        .all()
    )
    if not alerts:
        return counts

    current_price = float(product_view["current_price"])
    previous_price = float(product_view["previous_price"] or current_price)
    ref_date = product_view["latest_date"] or date.today().isoformat()

    drop_inr = max(0.0, previous_price - current_price)
    drop_pct = (drop_inr / previous_price) * 100.0 if previous_price > 0 else 0.0
    is_actual_drop = previous_price > current_price and (
        drop_pct >= ACTUAL_DROP_MIN_PCT or drop_inr >= ACTUAL_DROP_MIN_INR
    )

    best_forecast_price = product_view.get("best_forecast_price")
    best_horizon = product_view.get("best_forecast_horizon")
    expected_drop_pct = float(product_view.get("expected_drop_pct") or 0.0)
    confidence_level = product_view.get("confidence_level") or "Low"
    is_predicted_drop = (
        best_forecast_price is not None
        and float(best_forecast_price) < current_price
        and expected_drop_pct >= PREDICTED_DROP_MIN_PCT
        and confidence_level in ALLOWED_CONFIDENCE_FOR_ALERT
    )

    for alert in alerts:
        user = db.session.get(User, alert.user_id)
        if user is None:
            continue
        counts["checked"] += 1
        prev_last_notified = alert.last_notified_price

        if alert.notify_on_target and current_price <= float(alert.target_price_inr):
            res = _dispatch_alert_notification(
                alert=alert,
                user=user,
                product_view=product_view,
                notif_type="TARGET_REACHED",
                old_price=previous_price,
                new_price=current_price,
                ref_date=ref_date,
                prev_last_notified=prev_last_notified,
            )
            counts[res] = counts.get(res, 0) + 1

        if alert.notify_on_drop and is_actual_drop:
            res = _dispatch_alert_notification(
                alert=alert,
                user=user,
                product_view=product_view,
                notif_type="ACTUAL_DROP",
                old_price=previous_price,
                new_price=current_price,
                ref_date=ref_date,
                prev_last_notified=prev_last_notified,
            )
            counts[res] = counts.get(res, 0) + 1

        if alert.notify_on_prediction and is_predicted_drop:
            best_f = (product_view.get("forecasts") or {}).get(best_horizon) or {}
            pred_ref_date = best_f.get("target_date") or ref_date
            res = _dispatch_alert_notification(
                alert=alert,
                user=user,
                product_view=product_view,
                notif_type="PREDICTED_DROP",
                old_price=current_price,
                new_price=float(best_forecast_price),
                ref_date=pred_ref_date,
                prev_last_notified=prev_last_notified,
                forecast_horizon=best_horizon,
                confidence_level=confidence_level,
            )
            counts[res] = counts.get(res, 0) + 1

    return counts


def evaluate_all_active_alerts() -> dict:
    """Scheduled monitoring job: evaluate every product that has active PriceAlerts."""
    product_ids = [
        row[0]
        for row in db.session.query(PriceAlert.product_id)
        .filter(PriceAlert.is_active.is_(True))
        .distinct()
        .all()
    ]
    totals = {"products_checked": 0, "checked": 0, "SENT": 0, "FAILED": 0, "SKIPPED": 0, "DUPLICATE": 0}
    for pid in product_ids:
        totals["products_checked"] += 1
        res = evaluate_alerts_for_product(pid)
        for key in ("checked", "SENT", "FAILED", "SKIPPED", "DUPLICATE"):
            totals[key] += res.get(key, 0)
    logger.info("Scheduled alert check complete: %s", totals)
    return totals


def simulate_price_change(
    product_id: int,
    new_price_inr: float,
    seller: str = "PriceWise Demo Simulator",
) -> dict:
    """Append a simulated_update PriceHistory point, refresh forecasts, and evaluate alerts."""
    product = db.session.get(Product, product_id)
    if product is None or not product.is_active:
        raise ValueError("Product not found.")
    if new_price_inr <= 0:
        raise ValueError("Simulated price must be greater than ₹0.")

    latest = (
        PriceHistory.query.filter_by(product_id=product_id)
        .order_by(PriceHistory.date.desc())
        .first()
    )
    old_price = float(latest.price_inr) if latest else float(new_price_inr)
    next_date = (latest.date + timedelta(days=1)) if latest else date.today()
    new_price_clean = round(float(new_price_inr), 2)

    discount_pct = 0.0
    if old_price > new_price_clean:
        discount_pct = round(((old_price - new_price_clean) / old_price) * 100.0, 1)

    sim_row = PriceHistory(
        product_id=product_id,
        date=next_date,
        price_inr=new_price_clean,
        discount_pct=min(90.0, max(0.0, discount_pct)),
        seller=seller,
        demand_indicator=latest.demand_indicator if latest else 0.5,
        data_source="simulated_update",
    )
    db.session.add(sim_row)
    db.session.commit()

    # Refresh ML predictions for this product using the updated price history
    history_rows = (
        PriceHistory.query.filter_by(product_id=product_id)
        .order_by(PriceHistory.date.asc())
        .all()
    )
    forecasts = predict_for_product(product, history_rows)
    Prediction.query.filter_by(product_id=product_id).delete()
    now_dt = datetime.now(timezone.utc)
    for item in forecasts:
        db.session.add(
            Prediction(
                product_id=product_id,
                generated_at=now_dt,
                horizon_days=item["horizon_days"],
                target_date=item["target_date"],
                predicted_price_inr=item["predicted_price_inr"],
                lower_bound_inr=item["lower_bound_inr"],
                upper_bound_inr=item["upper_bound_inr"],
                model_name=item["model_name"],
                model_version=item["model_version"],
            )
        )
    db.session.commit()

    alert_summary = evaluate_alerts_for_product(product_id)
    return {
        "product_id": product_id,
        "product_name": product.name,
        "date": next_date.isoformat(),
        "old_price_inr": old_price,
        "new_price_inr": new_price_clean,
        "alert_summary": alert_summary,
    }
