"""Wishlist model linking users to saved and tracked products."""

from datetime import datetime, timezone

from app.extensions import db


class Wishlist(db.Model):
    """Saved product in a user's personal wishlist."""

    __tablename__ = "wishlists"
    __table_args__ = (
        db.UniqueConstraint("user_id", "product_id", name="uq_wishlist_user_product"),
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
    added_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    is_tracked = db.Column(db.Boolean, nullable=False, default=True)

    user = db.relationship("User", back_populates="wishlists")
    product = db.relationship("Product", back_populates="wishlists")

    def __repr__(self):
        return f"<Wishlist user_id={self.user_id} product_id={self.product_id}>"
