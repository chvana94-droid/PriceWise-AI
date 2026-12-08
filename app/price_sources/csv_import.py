"""Real-data CSV importer for authorized historical prices.

Imports validated rows into PriceHistory tagged `data_source='actual_import'`.
CLI usage: python -m app.price_sources.csv_import path/to/real_prices.csv
"""

import argparse
import csv
from datetime import date
from pathlib import Path

from app import create_app
from app.extensions import db
from app.models import PriceHistory, Product
from app.price_sources.base import PriceSource


REQUIRED_COLUMNS = {"date", "price_inr"}


class CsvImportError(ValueError):
    """Raised when an imported CSV fails schema or value validation."""


class CsvImportPriceSource(PriceSource):
    """Reads and validates an external CSV file of real INR historical prices."""

    source_name = "actual_import"

    def __init__(self, csv_path: str | Path):
        self.csv_path = Path(csv_path)

    def fetch_records(self) -> list[dict]:
        if not self.csv_path.is_file():
            raise FileNotFoundError(f"CSV file not found: {self.csv_path}")

        with self.csv_path.open("r", encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            if not reader.fieldnames:
                raise CsvImportError("CSV file is empty or missing a header row.")

            field_set = {col.strip() for col in reader.fieldnames}
            if not REQUIRED_COLUMNS.issubset(field_set):
                missing = sorted(REQUIRED_COLUMNS - field_set)
                raise CsvImportError(f"Missing required CSV columns: {', '.join(missing)}")
            if "product_id" not in field_set and "sku" not in field_set:
                raise CsvImportError("CSV must include either 'product_id' or 'sku' column.")

            records = []
            for idx, row in enumerate(reader, start=2):
                try:
                    parsed_date = date.fromisoformat(str(row["date"]).strip())
                except ValueError as exc:
                    raise CsvImportError(f"Row {idx}: invalid ISO date '{row['date']}'.") from exc

                try:
                    price = float(str(row["price_inr"]).strip())
                except ValueError as exc:
                    raise CsvImportError(f"Row {idx}: non-numeric price_inr '{row['price_inr']}'.") from exc
                if price <= 0:
                    raise CsvImportError(f"Row {idx}: price_inr must be > 0 (got {price}).")

                discount = float(row.get("discount_pct") or 0.0)
                demand = float(row.get("demand_indicator") or 0.5)
                seller = (row.get("seller") or "Authorized Import Source").strip()

                records.append(
                    {
                        "product_id": int(row["product_id"]) if row.get("product_id") else None,
                        "sku": str(row["sku"]).strip() if row.get("sku") else None,
                        "date": parsed_date,
                        "price_inr": price,
                        "discount_pct": max(0.0, min(100.0, discount)),
                        "seller": seller,
                        "demand_indicator": max(0.0, min(1.0, demand)),
                        "data_source": "actual_import",
                    }
                )
        return records


def import_csv_to_db(csv_path: str | Path) -> dict:
    """Validate and upsert CSV rows into the PriceHistory SQLite table."""
    source = CsvImportPriceSource(csv_path)
    rows = source.fetch_records()

    products_by_id = {p.id: p for p in Product.query.all()}
    products_by_sku = {p.sku: p for p in products_by_id.values()}

    inserted = 0
    updated = 0
    for row in rows:
        product = (
            products_by_id.get(row["product_id"])
            if row["product_id"] is not None
            else products_by_sku.get(row["sku"])
        )
        if product is None:
            raise CsvImportError(
                f"Unknown product reference (product_id={row['product_id']}, sku={row['sku']})."
            )

        existing = PriceHistory.query.filter_by(product_id=product.id, date=row["date"]).first()
        if existing:
            existing.price_inr = row["price_inr"]
            existing.discount_pct = row["discount_pct"]
            existing.seller = row["seller"]
            existing.demand_indicator = row["demand_indicator"]
            existing.data_source = "actual_import"
            updated += 1
        else:
            db.session.add(
                PriceHistory(
                    product_id=product.id,
                    date=row["date"],
                    price_inr=row["price_inr"],
                    discount_pct=row["discount_pct"],
                    seller=row["seller"],
                    demand_indicator=row["demand_indicator"],
                    data_source="actual_import",
                )
            )
            inserted += 1

    db.session.commit()
    return {"inserted": inserted, "updated": updated, "total": len(rows)}


def main():
    parser = argparse.ArgumentParser(description="Import authorized historical price CSV into PriceHistory.")
    parser.add_argument("csv_path", help="Path to CSV file with date, price_inr, and product_id or sku.")
    args = parser.parse_args()

    app = create_app()
    with app.app_context():
        summary = import_csv_to_db(args.csv_path)
        print(
            f"Imported {summary['total']} rows tagged 'actual_import' "
            f"(inserted={summary['inserted']}, updated={summary['updated']})."
        )


if __name__ == "__main__":
    main()
