"""User price-alert rule model."""

from datetime import datetime, timezone

from app.extensions import db


class PriceAlert(db.Model):
    """Per-user alert configuration for target price, actual drops, and ML forecasts."""

    __tablename__ = "price_alerts"
    __table_args__ = (
        db.CheckConstraint("target_price_inr > 0", name="ck_price_alert_positive_target"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    product_id = db.Column(
        db.Integer,
        db.ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    target_price_inr = db.Column(db.Float, nullable=False)
    notify_on_drop = db.Column(db.Boolean, nullable=False, default=True)
    notify_on_target = db.Column(db.Boolean, nullable=False, default=True)
    notify_on_prediction = db.Column(db.Boolean, nullable=False, default=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    last_notified_price = db.Column(db.Float, nullable=True)

    user = db.relationship("User", back_populates="alerts")
    product = db.relationship("Product", back_populates="alerts")
    notifications = db.relationship("Notification", back_populates="alert")

    def __repr__(self):
        return (
            f"<PriceAlert id={self.id} user={self.user_id} "
            f"product={self.product_id} target_inr={self.target_price_inr}>"
        )
