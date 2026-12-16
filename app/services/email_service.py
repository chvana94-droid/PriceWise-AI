"""SMTP email delivery service for PriceWise AI price alerts and test emails.

Reads SMTP settings from Flask app.config (sourced from environment / .env)
so credentials are never hardcoded or logged. Gracefully handles missing
configuration or network errors without crashing background jobs or routes.
"""

from email.message import EmailMessage
import logging
import smtplib

from flask import current_app

from app.utils import format_inr

logger = logging.getLogger(__name__)

_PLACEHOLDER_VALUES = {
    "",
    "your_gmail_address@gmail.com",
    "your_16_character_gmail_app_password",
    "change-me",
}

TEMPLATE_MAP = {
    "TARGET_REACHED": "emails/target_reached.html",
    "ACTUAL_DROP": "emails/actual_drop.html",
    "PREDICTED_DROP": "emails/predicted_drop.html",
    "TEST_EMAIL": "emails/test_email.html",
}


def is_smtp_configured(config=None) -> bool:
    """Return True when real (non-placeholder) SMTP credentials are configured."""
    cfg = config or current_app.config
    host = (cfg.get("SMTP_HOST") or "").strip()
    username = (cfg.get("SMTP_USERNAME") or "").strip()
    password = (cfg.get("SMTP_PASSWORD") or "").strip()
    if not host or username in _PLACEHOLDER_VALUES or password in _PLACEHOLDER_VALUES:
        return False
    return True


def build_notification_content(
    notif_type: str,
    user_name: str,
    product: dict,
    old_price: float | None = None,
    new_price: float | None = None,
    target_price: float | None = None,
    forecast_horizon: int | None = None,
    confidence_level: str | None = None,
) -> dict:
    """Render subject, plain-text summary, and HTML email body for a notification type."""
    base_url = (current_app.config.get("APP_BASE_URL") or "http://127.0.0.1:5000").rstrip("/")
    product_url = f"{base_url}/products/{product['id']}"
    alerts_url = f"{base_url}/alerts"

    old_str = format_inr(old_price) if old_price is not None else "—"
    new_str = format_inr(new_price) if new_price is not None else "—"
    target_str = format_inr(target_price) if target_price is not None else "—"

    drop_inr = max(0.0, (old_price or 0.0) - (new_price or 0.0))
    drop_pct = (
        round((drop_inr / old_price) * 100.0, 1)
        if old_price and old_price > 0 and new_price is not None
        else 0.0
    )

    if notif_type == "TARGET_REACHED":
        subject = f"[PriceWise AI] Target Price Reached: {product['name']} at {new_str}"
        summary_text = (
            f"Good news, {user_name}! {product['name']} reached {new_str}, "
            f"meeting your target price of {target_str}."
        )
    elif notif_type == "ACTUAL_DROP":
        subject = f"[PriceWise AI] Actual Price Drop (-{drop_pct}%): {product['name']} now {new_str}"
        summary_text = (
            f"Actual price drop detected for {product['name']}: price moved from "
            f"{old_str} to {new_str} (down {format_inr(drop_inr)}, -{drop_pct}%)."
        )
    elif notif_type == "PREDICTED_DROP":
        h_label = f"{forecast_horizon}-day" if forecast_horizon else "short-term"
        subject = f"[PriceWise AI] ML Forecast Estimate: {product['name']} may drop to {new_str}"
        summary_text = (
            f"Estimated ML forecast (not an actual price drop or guarantee): "
            f"{product['name']} (currently {old_str}) is forecasted around {new_str} "
            f"within {h_label} ({confidence_level or 'Medium'} confidence)."
        )
    else:
        raise ValueError(f"Unsupported notification type: {notif_type}")

    html_body = current_app.jinja_env.get_template(TEMPLATE_MAP[notif_type]).render(
        user_name=user_name,
        product=product,
        old_price=old_price,
        new_price=new_price,
        target_price=target_price,
        drop_inr=drop_inr,
        drop_pct=drop_pct,
        forecast_horizon=forecast_horizon,
        confidence_level=confidence_level or "Medium",
        product_url=product_url,
        alerts_url=alerts_url,
        summary_text=summary_text,
    )
    return {
        "subject": subject,
        "text_body": f"{summary_text}\n\nView product: {product_url}\nManage alerts: {alerts_url}",
        "html_body": html_body,
    }


def send_email(recipient_email: str, subject: str, text_body: str, html_body: str) -> tuple[bool, str | None]:
    """Send an email via TLS SMTP or log-only mode. Returns (ok, error_message)."""
    cfg = current_app.config
    backend = (cfg.get("MAIL_BACKEND") or "smtp").lower()

    if backend == "log":
        logger.info("Log-only email to %s | Subject: %s", recipient_email, subject)
        return True, None

    if not is_smtp_configured(cfg):
        return False, "SMTP credentials are not configured."

    host = cfg["SMTP_HOST"]
    port = int(cfg.get("SMTP_PORT", 587))
    username = cfg["SMTP_USERNAME"]
    password = cfg["SMTP_PASSWORD"]
    from_name = cfg.get("MAIL_FROM_NAME", "PriceWise AI")

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"{from_name} <{username}>"
    msg["To"] = recipient_email
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")

    try:
        with smtplib.SMTP(host, port, timeout=15) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(username, password)
            server.send_message(msg)
        return True, None
    except (smtplib.SMTPException, OSError) as exc:
        # Never expose credentials in error messages or logs
        safe_msg = f"SMTP delivery failed ({exc.__class__.__name__})."
        logger.warning("Email send failed for %s: %s", recipient_email, safe_msg)
        return False, safe_msg


def send_test_email(user) -> tuple[bool, str]:
    """Send a diagnostic test email to the logged-in user and return (ok, user_message)."""
    if not is_smtp_configured() and (current_app.config.get("MAIL_BACKEND") or "smtp").lower() != "log":
        return (
            False,
            "Email settings are not configured yet. Copy .env.example to .env and add your "
            "SMTP_USERNAME and Gmail App Password to send real test emails.",
        )

    base_url = (current_app.config.get("APP_BASE_URL") or "http://127.0.0.1:5000").rstrip("/")
    subject = "[PriceWise AI] Test Email — Alert Delivery Check"
    html_body = current_app.jinja_env.get_template(TEMPLATE_MAP["TEST_EMAIL"]).render(
        user_name=user.name,
        user_email=user.email,
        alerts_url=f"{base_url}/alerts",
    )
    text_body = (
        f"Hello {user.name},\n\n"
        "This is a test email from PriceWise AI confirming your SMTP alert settings work.\n"
        f"Manage alerts: {base_url}/alerts\n"
    )
    ok, err = send_email(user.email, subject, text_body, html_body)
    if ok:
        return True, f"Test email sent successfully to {user.email}."
    return False, err or "Could not send test email."
