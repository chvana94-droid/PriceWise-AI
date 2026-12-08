"""ML model evaluation metrics storage across horizons."""

from datetime import datetime, timezone

from app.extensions import db


class ModelPerformance(db.Model):
    """Evaluation metrics (MAE, RMSE, MAPE) per algorithm and forecast horizon."""

    __tablename__ = "model_performance"
    __table_args__ = (
        db.CheckConstraint("horizon_days IN (7, 15, 30)", name="ck_perf_horizon"),
    )

    id = db.Column(db.Integer, primary_key=True)
    model_name = db.Column(db.String(64), nullable=False)
    horizon_days = db.Column(db.Integer, nullable=False)
    mae = db.Column(db.Float, nullable=False)
    rmse = db.Column(db.Float, nullable=False)
    mape = db.Column(db.Float, nullable=False)
    train_rows = db.Column(db.Integer, nullable=False, default=0)
    val_rows = db.Column(db.Integer, nullable=False, default=0)
    test_rows = db.Column(db.Integer, nullable=False, default=0)
    is_best = db.Column(db.Boolean, nullable=False, default=False)
    trained_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    model_version = db.Column(db.String(32), nullable=False, default="v1.0")

    def __repr__(self):
        return (
            f"<ModelPerformance model={self.model_name!r} h={self.horizon_days} "
            f"mae={self.mae:.2f} best={self.is_best}>"
        )
