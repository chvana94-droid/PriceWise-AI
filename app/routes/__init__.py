"""Blueprint registration for all PriceWise AI route modules."""

from app.routes.alerts import alerts_bp
from app.routes.api import api_bp
from app.routes.auth import auth_bp
from app.routes.dashboard import dashboard_bp
from app.routes.main import main_bp
from app.routes.products import products_bp
from app.routes.wishlist import wishlist_bp


def register_blueprints(app):
    """Attach every modular blueprint to the Flask app."""
    app.register_blueprint(main_bp)
    app.register_blueprint(products_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(wishlist_bp)
    app.register_blueprint(alerts_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(api_bp)
