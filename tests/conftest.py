"""Shared pytest fixtures for PriceWise AI with isolated in-memory SQLite."""

from datetime import date
import pytest

from app import create_app
from app.extensions import db
from app.models import PriceHistory, Product
from data.generate_dataset import generate_rows
from scripts.seed_products import CATALOGUE_PRODUCTS


@pytest.fixture()
def app():
    """Create a Flask app with a freshly seeded in-memory SQLite database."""
    application = create_app("testing")
    with application.app_context():
        db.create_all()
        for item in CATALOGUE_PRODUCTS:
            db.session.add(
                Product(
                    id=item["id"],
                    sku=item["sku"],
                    name=item["name"],
                    brand=item["brand"],
                    category=item["category"],
                    image_path=item["image_path"],
                    description=item["description"],
                    rating_sample=item["rating_sample"],
                    popularity_sample=item["popularity_sample"],
                    is_active=True,
                )
            )
        db.session.commit()

        # Seed 380 days per product so 7D, 30D, 90D, 6M, and 1Y ranges are distinct and fast.
        rows = generate_rows(end_date=date(2026, 12, 8), days=380, seed=42)
        mappings = [
            {
                "product_id": r["product_id"],
                "date": date.fromisoformat(r["date"]),
                "price_inr": float(r["price_inr"]),
                "discount_pct": float(r["discount_pct"]),
                "seller": r["seller"],
                "demand_indicator": float(r["demand_indicator"]),
                "data_source": r["data_source"],
            }
            for r in rows
        ]
        db.session.bulk_insert_mappings(PriceHistory, mappings)
        db.session.commit()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    """Return a Flask test client for making HTTP requests without a live server."""
    return app.test_client()
