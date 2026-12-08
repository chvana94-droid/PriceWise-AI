"""User account model for authentication, wishlists, alerts, and notifications."""

from datetime import datetime, timezone
from flask_login import UserMixin

from app.extensions import db


class User(UserMixin, db.Model):
    """Registered PriceWise AI user."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    email_notifications_enabled = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    wishlists = db.relationship(
        "Wishlist", back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )
    alerts = db.relationship(
        "PriceAlert", back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )
    notifications = db.relationship(
        "Notification", back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )

    def __repr__(self):
        return f"<User id={self.id} email={self.email!r}>"
