"""Daily historical price records per product in Indian Rupees (INR)."""

from app.extensions import db


class PriceHistory(db.Model):
    """One daily price observation for a product, tagged by data_source."""

    __tablename__ = "price_history"
    __table_args__ = (
        db.UniqueConstraint("product_id", "date", name="uq_price_history_product_date"),
        db.CheckConstraint("price_inr > 0", name="ck_price_history_positive_price"),
        db.CheckConstraint(
            "data_source IN ('synthetic', 'actual_import', 'simulated_update')",
            name="ck_price_history_data_source",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(
        db.Integer,
        db.ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    date = db.Column(db.Date, nullable=False, index=True)
    price_inr = db.Column(db.Float, nullable=False)
    discount_pct = db.Column(db.Float, nullable=False, default=0.0)
    seller = db.Column(db.String(120), nullable=False, default="PriceWise Demo Store A")
    demand_indicator = db.Column(db.Float, nullable=False, default=0.5)
    data_source = db.Column(db.String(32), nullable=False, default="synthetic")

    product = db.relationship("Product", back_populates="price_history")

    def __repr__(self):
        return (
            f"<PriceHistory product_id={self.product_id} date={self.date} "
            f"price_inr={self.price_inr} source={self.data_source!r}>"
        )
