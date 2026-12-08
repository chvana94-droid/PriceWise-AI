"""Stage 3 tests: ORM constraints, synthetic CSV dataset, CSV importer, and history charts."""

from datetime import date, timedelta
import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import PriceHistory, Product, User
from app.price_sources.csv_import import CsvImportError, import_csv_to_db
from app.services.catalog_service import get_product_by_id
from data.generate_dataset import generate_rows


def test_orm_models_and_constraints(app):
    """Verify PriceHistory unique constraint, positive-price check, and cascade delete."""
    with app.app_context():
        # Duplicate (product_id, date) must fail
        existing = PriceHistory.query.filter_by(product_id=1).first()
        dup = PriceHistory(
            product_id=1,
            date=existing.date,
            price_inr=50000,
            discount_pct=5.0,
            seller="Test Seller",
            demand_indicator=0.5,
            data_source="synthetic",
        )
        db.session.add(dup)
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()

        # Non-positive price must fail check constraint
        bad_price = PriceHistory(
            product_id=1,
            date=date(2099, 1, 1),
            price_inr=0,
            discount_pct=0.0,
            seller="Test Seller",
            demand_indicator=0.5,
            data_source="synthetic",
        )
        db.session.add(bad_price)
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()

        # Cascade delete works when deleting a product
        temp_product = Product(
            sku="PW-TMP-999",
            name="Temp Product",
            brand="Demo",
            category="Smartphones",
            image_path="images/products/1.jpg",
            description="Temp cascade check",
        )
        db.session.add(temp_product)
        db.session.flush()
        db.session.add(
            PriceHistory(
                product_id=temp_product.id,
                date=date(2026, 1, 1),
                price_inr=10000,
                data_source="synthetic",
            )
        )
        db.session.commit()
        pid = temp_product.id
        db.session.delete(temp_product)
        db.session.commit()
        assert PriceHistory.query.filter_by(product_id=pid).count() == 0

        # User table exists and is queryable
        assert User.query.count() == 0


def test_synthetic_dataset_generator_reproducible_and_full_size():
    """Verify 730 days x 18 products = 13,140 synthetic rows with fixed seed."""
    rows_a = generate_rows(end_date=date(2026, 12, 8), days=730, seed=42)
    rows_b = generate_rows(end_date=date(2026, 12, 8), days=730, seed=42)
    assert len(rows_a) == 13140
    assert rows_a[0] == rows_b[0]
    assert rows_a[-1] == rows_b[-1]
    assert all(r["data_source"] == "synthetic" and r["price_inr"] > 0 for r in rows_a)


def test_computed_metrics_update_from_price_history(app):
    """Adding a newer PriceHistory row updates current_price, previous_price, and min_price."""
    with app.app_context():
        before = get_product_by_id(1)
        new_date = date.fromisoformat(before["latest_date"]) + timedelta(days=1)
        low_price = max(500.0, before["min_price"] - 2500.0)
        db.session.add(
            PriceHistory(
                product_id=1,
                date=new_date,
                price_inr=low_price,
                discount_pct=25.0,
                seller="PriceWise Demo Store A",
                demand_indicator=0.9,
                data_source="simulated_update",
            )
        )
        db.session.commit()

        after = get_product_by_id(1)
        assert after["current_price"] == low_price
        assert after["previous_price"] == before["current_price"]
        assert after["min_price"] == low_price
        assert after["data_source_label"] == "Simulated Update (Demo)"


def test_csv_importer_validates_and_imports_actual_data(app, tmp_path):
    """Valid CSV imports rows tagged actual_import; invalid CSV raises CsvImportError."""
    valid_csv = tmp_path / "real_prices.csv"
    valid_csv.write_text(
        "sku,date,price_inr,discount_pct,seller,demand_indicator\n"
        "PW-SM-001,2026-12-09,58999,18.5,Authorized Partner Store,0.85\n",
        encoding="utf-8",
    )
    with app.app_context():
        summary = import_csv_to_db(valid_csv)
        assert summary["inserted"] == 1
        imported = PriceHistory.query.filter_by(product_id=1, date=date(2026, 12, 9)).first()
        assert imported is not None
        assert imported.data_source == "actual_import"
        assert imported.price_inr == 58999

    bad_csv = tmp_path / "bad_prices.csv"
    bad_csv.write_text("sku,date,price_inr\nPW-SM-001,2026-12-10,-500\n", encoding="utf-8")
    with app.app_context():
        with pytest.raises(CsvImportError):
            import_csv_to_db(bad_csv)


def test_history_api_ranges_and_history_page(client):
    """Verify /api/products/<id>/history for all ranges and /history HTML page."""
    expected_counts = {"7D": 7, "30D": 30, "90D": 90, "6M": 180, "1Y": 365, "ALL": 380}
    for range_key, expected_len in expected_counts.items():
        resp = client.get(f"/api/products/1/history?range={range_key}")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["currency"] == "INR"
        assert len(data["prices"]) == expected_len
        assert len(data["dates"]) == expected_len
        assert data["data_source_label"] == "Synthetic Demo Data"
        assert len(data["monthly_avg"]) > 0

    bad_range = client.get("/api/products/1/history?range=INVALID")
    assert bad_range.status_code == 400

    missing = client.get("/api/products/999/history?range=30D")
    assert missing.status_code == 404

    page_resp = client.get("/history?product_id=1&range=90D")
    assert page_resp.status_code == 200
    html = page_resp.get_data(as_text=True)
    assert "Historical Price Analysis" in html
    assert "Synthetic Demo Data" in html
    assert "Seasonal Monthly Average" in html
