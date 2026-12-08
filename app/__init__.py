"""Flask application factory for PriceWise AI."""

import os
from datetime import datetime
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from sqlalchemy import event
from sqlalchemy.engine import Engine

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

    @login_manager.user_loader
    def load_user(user_id):
        """Load the logged-in user by primary key for Flask-Login."""
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    # Register Jinja template filter for Indian Rupee formatting
    app.jinja_env.filters["inr"] = format_inr

    @app.context_processor
    def inject_globals():
        """Make branding metadata and shared counters available to every template."""
        return {
            "app_name": app.config["APP_NAME"],
            "app_tagline": app.config["APP_TAGLINE"],
            "official_title": app.config["OFFICIAL_PROJECT_TITLE"],
            "wishlist_count": 0,
            "current_year": datetime.now().year,
        }

    # Register all application blueprints
    from app.routes import register_blueprints

    register_blueprints(app)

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
