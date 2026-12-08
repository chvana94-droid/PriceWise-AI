"""Export all SQLAlchemy ORM models so metadata registration is automatic."""

from app.models.alert import PriceAlert
from app.models.model_performance import ModelPerformance
from app.models.notification import Notification
from app.models.price_history import PriceHistory
from app.models.prediction import Prediction
from app.models.product import Product
from app.models.user import User
from app.models.wishlist import Wishlist

__all__ = [
    "User",
    "Product",
    "PriceHistory",
    "Prediction",
    "Wishlist",
    "PriceAlert",
    "Notification",
    "ModelPerformance",
]
