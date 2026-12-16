"""Authentication and user profile routes with Werkzeug password hashing and rate limiting."""

from collections import defaultdict
from datetime import datetime, timedelta, timezone
import re
from urllib.parse import urlparse

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models import PriceAlert, User, Wishlist
from app.services.catalog_service import get_product_by_id
from app.services.email_service import is_smtp_configured, send_test_email

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_LOGIN_ATTEMPTS = 5
LOGIN_WINDOW_MINUTES = 5

# Simple in-memory failed-login tracker keyed by (ip_address, email)
_FAILED_LOGIN_ATTEMPTS: dict[str, list[datetime]] = defaultdict(list)


def clear_login_rate_limits():
    """Reset in-memory login attempt tracking (helpful in automated tests)."""
    _FAILED_LOGIN_ATTEMPTS.clear()


def _is_rate_limited(key: str) -> bool:
    """Return True if key has >= MAX_LOGIN_ATTEMPTS failed logins in the active window."""
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=LOGIN_WINDOW_MINUTES)
    recent = [ts for ts in _FAILED_LOGIN_ATTEMPTS[key] if ts > cutoff]
    _FAILED_LOGIN_ATTEMPTS[key] = recent
    return len(recent) >= MAX_LOGIN_ATTEMPTS


def _record_failed_attempt(key: str):
    _FAILED_LOGIN_ATTEMPTS[key].append(datetime.now(timezone.utc))


def _validate_password_strength(password: str) -> str | None:
    """Enforce basic password strength: at least 8 chars, 1 letter, and 1 digit."""
    if len(password) < 8:
        return "Password must be at least 8 characters long."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "Password must include at least one letter and one number."
    return None


def _is_safe_redirect_url(target: str) -> bool:
    """Prevent open-redirect attacks by allowing only local relative URLs."""
    if not target:
        return False
    parsed = urlparse(target)
    return parsed.scheme == "" and parsed.netloc == "" and target.startswith("/")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Register a new PriceWise AI user account."""
    if current_user.is_authenticated:
        return redirect(url_for("main.home"))

    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""

        if len(name) < 2:
            flash("Please enter your full name (at least 2 characters).", "danger")
            return render_template("auth/register.html", form_data={"name": name, "email": email}), 400

        if not EMAIL_REGEX.match(email):
            flash("Please enter a valid email address.", "danger")
            return render_template("auth/register.html", form_data={"name": name, "email": email}), 400

        pw_err = _validate_password_strength(password)
        if pw_err:
            flash(pw_err, "danger")
            return render_template("auth/register.html", form_data={"name": name, "email": email}), 400

        if password != confirm_password:
            flash("Password and confirmation password do not match.", "danger")
            return render_template("auth/register.html", form_data={"name": name, "email": email}), 400

        if User.query.filter_by(email=email).first() is not None:
            flash("An account with this email already exists. Please log in.", "warning")
            return render_template("auth/register.html", form_data={"name": name, "email": email}), 409

        try:
            user = User(
                name=name,
                email=email,
                password_hash=generate_password_hash(password),
                email_notifications_enabled=True,
            )
            db.session.add(user)
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            flash("Could not create your account due to a database error. Please try again.", "danger")
            return render_template("auth/register.html", form_data={"name": name, "email": email}), 500

        login_user(user)
        flash(f"Welcome to PriceWise AI, {user.name}!", "success")
        return redirect(url_for("main.home"))

    return render_template("auth/register.html", form_data={})


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate an existing user with rate limiting and safe next-URL redirect."""
    if current_user.is_authenticated:
        return redirect(url_for("main.home"))

    next_url = request.args.get("next") or request.form.get("next") or ""

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        remember = bool(request.form.get("remember"))
        rate_key = f"{request.remote_addr or 'local'}:{email}"

        if _is_rate_limited(rate_key):
            flash(
                f"Too many failed login attempts. Please wait {LOGIN_WINDOW_MINUTES} minutes and try again.",
                "danger",
            )
            return render_template("auth/login.html", email=email, next_url=next_url), 429

        user = User.query.filter_by(email=email).first()
        if user is None or not check_password_hash(user.password_hash, password):
            _record_failed_attempt(rate_key)
            flash("Invalid email or password.", "danger")
            return render_template("auth/login.html", email=email, next_url=next_url), 401

        _FAILED_LOGIN_ATTEMPTS.pop(rate_key, None)
        login_user(user, remember=remember)
        flash(f"Welcome back, {user.name}!", "success")

        if _is_safe_redirect_url(next_url):
            return redirect(next_url)
        return redirect(url_for("main.home"))

    return render_template("auth/login.html", email="", next_url=next_url)


@auth_bp.route("/logout", methods=["POST", "GET"])
@login_required
def logout():
    """Sign out the current user."""
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("main.home"))


@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    """View and update profile details, notification preference, and password."""
    if request.method == "POST":
        action = request.form.get("action", "update_profile")

        if action == "update_profile":
            new_name = (request.form.get("name") or "").strip()
            new_email = (request.form.get("email") or "").strip().lower()
            notify_enabled = bool(request.form.get("email_notifications_enabled"))

            if len(new_name) < 2:
                flash("Name must be at least 2 characters long.", "danger")
                return redirect(url_for("auth.profile"))

            if not EMAIL_REGEX.match(new_email):
                flash("Please enter a valid email address.", "danger")
                return redirect(url_for("auth.profile"))

            dup = User.query.filter(User.email == new_email, User.id != current_user.id).first()
            if dup is not None:
                flash("That email address is already registered to another account.", "warning")
                return redirect(url_for("auth.profile"))

            try:
                current_user.name = new_name
                current_user.email = new_email
                current_user.email_notifications_enabled = notify_enabled
                db.session.commit()
                flash("Profile settings updated.", "success")
            except SQLAlchemyError:
                db.session.rollback()
                flash("Could not update profile due to a database error.", "danger")
            return redirect(url_for("auth.profile"))

        if action == "change_password":
            curr_pw = request.form.get("current_password") or ""
            new_pw = request.form.get("new_password") or ""
            confirm_pw = request.form.get("confirm_password") or ""

            if not check_password_hash(current_user.password_hash, curr_pw):
                flash("Current password is incorrect.", "danger")
                return redirect(url_for("auth.profile"))

            pw_err = _validate_password_strength(new_pw)
            if pw_err:
                flash(pw_err, "danger")
                return redirect(url_for("auth.profile"))

            if new_pw != confirm_pw:
                flash("New passwords do not match.", "danger")
                return redirect(url_for("auth.profile"))

            try:
                current_user.password_hash = generate_password_hash(new_pw)
                db.session.commit()
                flash("Password changed successfully.", "success")
            except SQLAlchemyError:
                db.session.rollback()
                flash("Could not change password due to a database error.", "danger")
            return redirect(url_for("auth.profile"))

    wishlist_rows = (
        Wishlist.query.filter_by(user_id=current_user.id)
        .order_by(Wishlist.added_at.desc())
        .all()
    )
    tracked_products = []
    for row in wishlist_rows:
        p = get_product_by_id(row.product_id)
        if p:
            p["is_tracked"] = row.is_tracked
            tracked_products.append(p)

    alerts = (
        PriceAlert.query.filter_by(user_id=current_user.id)
        .order_by(PriceAlert.created_at.desc())
        .all()
    )

    return render_template(
        "profile.html",
        tracked_products=tracked_products,
        alerts=alerts,
        smtp_configured=is_smtp_configured(),
    )


@auth_bp.route("/profile/test-email", methods=["POST"])
@login_required
def send_profile_test_email():
    """Send a diagnostic SMTP test email to the logged-in user's address."""
    ok, message = send_test_email(current_user)
    flash(message, "success" if ok else "warning")
    return redirect(url_for("auth.profile"))
