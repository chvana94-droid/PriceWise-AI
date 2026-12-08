"""ML price forecast records (7, 15, and 30 days ahead)."""

from datetime import datetime, timezone

from app.extensions import db


class Prediction(db.Model):
    """Stores generated ML price forecasts and uncertainty bounds in INR."""

    __tablename__ = "predictions"
    __table_args__ = (
        db.CheckConstraint("horizon_days IN (7, 15, 30)", name="ck_prediction_horizon"),
        db.CheckConstraint("predicted_price_inr > 0", name="ck_prediction_positive_price"),
    )

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(
        db.Integer,
        db.ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    generated_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    horizon_days = db.Column(db.Integer, nullable=False)
    target_date = db.Column(db.Date, nullable=False)
    predicted_price_inr = db.Column(db.Float, nullable=False)
    lower_bound_inr = db.Column(db.Float, nullable=False)
    upper_bound_inr = db.Column(db.Float, nullable=False)
    model_name = db.Column(db.String(64), nullable=False)
    model_version = db.Column(db.String(32), nullable=False, default="v1.0")

    product = db.relationship("Product", back_populates="predictions")

    def __repr__(self):
        return (
            f"<Prediction product_id={self.product_id} h={self.horizon_days} "
            f"predicted_inr={self.predicted_price_inr}>"
        )
