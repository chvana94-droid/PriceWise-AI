"""Product metadata model for the demo e-commerce catalogue."""

from app.extensions import db


class Product(db.Model):
    """Tracked e-commerce product entry (demo catalogue or imported item)."""

    __tablename__ = "products"

    id = db.Column(db.Integer, primary_key=True)
    sku = db.Column(db.String(40), unique=True, nullable=False)
    name = db.Column(db.String(200), nullable=False)
    brand = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(100), nullable=False, index=True)
    image_path = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=False)
    rating_sample = db.Column(db.Float, nullable=False, default=4.5)
    popularity_sample = db.Column(db.Integer, nullable=False, default=80)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    price_history = db.relationship(
        "PriceHistory",
        back_populates="product",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="PriceHistory.date",
    )
    predictions = db.relationship(
        "Prediction",
        back_populates="product",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    wishlists = db.relationship(
        "Wishlist",
        back_populates="product",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    alerts = db.relationship(
        "PriceAlert",
        back_populates="product",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def __repr__(self):
        return f"<Product id={self.id} sku={self.sku!r} name={self.name!r}>"
