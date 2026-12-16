"""Flask application factory for PriceWise AI."""

import atexit
import os
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from dotenv import load_dotenv
from flask import Flask, jsonify, redirect, render_template, request, url_for, has_request_context
from flask_login import current_user
from sqlalchemy import event
from sqlalchemy.engine import Engine

from app import extensions
from app.config import CONFIG_MAP, INSTANCE_DIR
from app.extensions import csrf, db, login_manager
from app.utils import format_inr


@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, connection_record):
    """Ensure SQLite enforces ON DELETE CASCADE and foreign-key constraints."""
    if dbapi_connection.__class__.__module__.startswith("sqlite3"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def create_app(config_name=None):
    """Create and configure a Flask application instance."""
    load_dotenv()

    app = Flask(__name__, instance_path=str(INSTANCE_DIR))
    INSTANCE_DIR.mkdir(parents=True, exist_ok=True)

    env_name = config_name or os.environ.get("FLASK_ENV", "development")
    config_cls = CONFIG_MAP.get(env_name, CONFIG_MAP["development"])
    app.config.from_object(config_cls)

    # Initialize Flask extensions
    db.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please log in to access your wishlist and price alerts."
    login_manager.login_message_category = "info"

    # Import ORM models so SQLAlchemy metadata registers all tables
    from app import models as _models  # noqa: F401
    from app.models.user import User
    from app.models.wishlist import Wishlist

    @login_manager.user_loader
    def load_user(user_id):
        """Load the logged-in user by primary key for Flask-Login."""
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    @login_manager.unauthorized_handler
    def handle_unauthorized():
        """Return JSON 401 for unauthenticated /api/ calls; redirect browser pages to login."""
        if request.path.startswith("/api/"):
            return (
                jsonify(
                    {
                        "error": "Please log in to perform this action.",
                        "login_url": url_for("auth.login"),
                        "status": 401,
                    }
                ),
                401,
            )
        return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))

    # Register Jinja template filter for Indian Rupee formatting
    app.jinja_env.filters["inr"] = format_inr

    @app.context_processor
    def inject_globals():
        """Make branding metadata and per-user wishlist state available to every template."""
        wishlist_ids = set()
        if has_request_context() and getattr(current_user, "is_authenticated", False):
            wishlist_ids = {
                row.product_id
                for row in Wishlist.query.with_entities(Wishlist.product_id)
                .filter_by(user_id=current_user.id)
                .all()
            }
        return {
            "app_name": app.config["APP_NAME"],
            "app_tagline": app.config["APP_TAGLINE"],
            "official_title": app.config["OFFICIAL_PROJECT_TITLE"],
            "wishlist_count": len(wishlist_ids),
            "user_wishlist_ids": wishlist_ids,
            "current_year": datetime.now().year,
        }

    # Register all application blueprints
    from app.routes import register_blueprints

    register_blueprints(app)

    # Initialize APScheduler safely (disabled in tests and reloader parent process)
    _init_scheduler(app)

    # Global error handlers (return JSON for /api/* requests, HTML pages otherwise)
    @app.errorhandler(404)
    def not_found_error(error):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Resource not found", "status": 404}), 404
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        if request.path.startswith("/api/"):
            return jsonify({"error": "Internal server error", "status": 500}), 500
        return render_template("errors/500.html"), 500

    return app


def _scheduled_alert_job(app: Flask):
    """Run active price-alert evaluation inside an explicit Flask app context."""
    from app.services.alert_service import evaluate_all_active_alerts

    with app.app_context():
        evaluate_all_active_alerts()


def _init_scheduler(app: Flask):
    """Start APScheduler once per live server process, avoiding duplicate reloader jobs."""
    if app.config.get("TESTING") or not app.config.get("SCHEDULER_ENABLED", True):
        return

    # In Flask debug mode, skip the outer reloader watcher process.
    if app.debug and os.environ.get("WERKZEUG_RUN_MAIN") not in (None, "true"):
        return

    if extensions.scheduler is not None and extensions.scheduler.running:
        return

    interval_minutes = max(1, int(app.config.get("ALERT_CHECK_INTERVAL_MINUTES", 60)))
    sched = BackgroundScheduler(daemon=True)
    sched.add_job(
        func=_scheduled_alert_job,
        args=[app],
        trigger="interval",
        minutes=interval_minutes,
        id="pricewise_alert_monitor",
        replace_existing=True,
    )
    sched.start()
    extensions.scheduler = sched

    def _shutdown_scheduler():
        if extensions.scheduler is not None and extensions.scheduler.running:
            extensions.scheduler.shutdown(wait=False)

    atexit.register(_shutdown_scheduler)
