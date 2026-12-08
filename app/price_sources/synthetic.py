"""Synthetic demonstration price source reading data/raw/synthetic_price_history.csv."""

import csv
from datetime import date
from pathlib import Path

from app.price_sources.base import PriceSource
from data.generate_dataset import OUTPUT_CSV, write_dataset_csv


class SyntheticPriceSource(PriceSource):
    """Loads synthetic demonstration price records tagged data_source='synthetic'."""

    source_name = "synthetic"

    def __init__(self, csv_path: Path | None = None):
        self.csv_path = Path(csv_path) if csv_path else OUTPUT_CSV

    def fetch_records(self) -> list[dict]:
        if not self.csv_path.exists():
            write_dataset_csv(self.csv_path)

        records = []
        with self.csv_path.open("r", encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                records.append(
                    {
                        "product_id": int(row["product_id"]),
                        "date": date.fromisoformat(row["date"]),
                        "price_inr": float(row["price_inr"]),
                        "discount_pct": float(row.get("discount_pct", 0.0)),
                        "seller": row.get("seller", "PriceWise Demo Store A"),
                        "demand_indicator": float(row.get("demand_indicator", 0.5)),
                        "data_source": "synthetic",
                    }
                )
        return records
