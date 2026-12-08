"""Notification history and deduplication log model."""

from datetime import datetime, timezone

from app.extensions import db


class Notification(db.Model):
    """Audit log of every email alert attempt (SENT, FAILED, or SKIPPED)."""

    __tablename__ = "notifications"
    __table_args__ = (
        db.CheckConstraint(
            "type IN ('TARGET_REACHED', 'ACTUAL_DROP', 'PREDICTED_DROP')",
            name="ck_notification_type",
        ),
        db.CheckConstraint(
            "status IN ('SENT', 'FAILED', 'SKIPPED')",
            name="ck_notification_status",
        ),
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
    alert_id = db.Column(
        db.Integer,
        db.ForeignKey("price_alerts.id", ondelete="SET NULL"),
        nullable=True,
    )
    type = db.Column(db.String(32), nullable=False)
    subject = db.Column(db.String(255), nullable=False)
    message = db.Column(db.Text, nullable=False)
    old_price_inr = db.Column(db.Float, nullable=True)
    new_price_inr = db.Column(db.Float, nullable=True)
    dedupe_key = db.Column(db.String(255), unique=True, nullable=False)
    status = db.Column(db.String(16), nullable=False, default="SKIPPED")
    error_message = db.Column(db.Text, nullable=True)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    user = db.relationship("User", back_populates="notifications")
    product = db.relationship("Product")
    alert = db.relationship("PriceAlert", back_populates="notifications")

    def __repr__(self):
        return f"<Notification id={self.id} type={self.type!r} status={self.status!r}>"
