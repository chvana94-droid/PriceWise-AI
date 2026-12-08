# Synthetic demonstration data generated for training and demo; not real marketplace prices.
"""Generate 730 days of synthetic daily price history for all 18 demo products.

Output: data/raw/synthetic_price_history.csv (13,140 rows).
Run with: python data/generate_dataset.py
"""

import csv
from collections import defaultdict
from datetime import date, timedelta
import math
from pathlib import Path
import random
import sys

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from scripts.seed_products import CATALOGUE_PRODUCTS

RANDOM_SEED = 42
DAYS_HISTORY = 730
OUTPUT_CSV = BASE_DIR / "data" / "raw" / "synthetic_price_history.csv"

CSV_COLUMNS = [
    "product_id",
    "product_name",
    "brand",
    "category",
    "date",
    "price_inr",
    "discount_pct",
    "seller",
    "demand_indicator",
    "data_source",
]

# Category-specific drift and volatility so products behave realistically over 2 years.
CATEGORY_DYNAMICS = {
    "Smartphones": {"annual_drift": -0.09, "volatility": 0.018, "sale_sensitivity": 1.25},
    "Laptops": {"annual_drift": -0.07, "volatility": 0.016, "sale_sensitivity": 1.15},
    "Headphones": {"annual_drift": -0.06, "volatility": 0.022, "sale_sensitivity": 1.20},
    "Tablets": {"annual_drift": -0.05, "volatility": 0.015, "sale_sensitivity": 1.10},
    "Cameras": {"annual_drift": -0.04, "volatility": 0.014, "sale_sensitivity": 0.95},
    "Smartwatches": {"annual_drift": -0.08, "volatility": 0.024, "sale_sensitivity": 1.30},
    "Women's Dresses": {"annual_drift": 0.01, "volatility": 0.028, "sale_sensitivity": 1.35},
    "Men's Clothing": {"annual_drift": 0.01, "volatility": 0.025, "sale_sensitivity": 1.30},
    "Shoes & Footwear": {"annual_drift": 0.00, "volatility": 0.024, "sale_sensitivity": 1.25},
    "Handbags": {"annual_drift": 0.02, "volatility": 0.026, "sale_sensitivity": 1.30},
    "Home Appliances": {"annual_drift": -0.03, "volatility": 0.018, "sale_sensitivity": 1.15},
    "Gaming": {"annual_drift": -0.02, "volatility": 0.014, "sale_sensitivity": 0.90},
    "Sports": {"annual_drift": 0.01, "volatility": 0.020, "sale_sensitivity": 1.10},
    "Beauty": {"annual_drift": 0.02, "volatility": 0.018, "sale_sensitivity": 1.15},
    "Televisions": {"annual_drift": -0.08, "volatility": 0.020, "sale_sensitivity": 1.30},
}

DEMO_SELLERS = [
    "PriceWise Demo Store A",
    "PriceWise Demo Store B",
    "PriceWise Demo Store C",
    "PriceWise Demo Store D",
]


def _indian_sale_discount_boost(d: date) -> float:
    """Return extra sale-event discount fraction for major Indian e-commerce sale windows."""
    m, day = d.month, d.day
    # Republic Day Sale (Jan 20-26)
    if m == 1 and 20 <= day <= 26:
        return 0.09
    # Summer Sale (May 10-18)
    if m == 5 and 10 <= day <= 18:
        return 0.07
    # Independence Day Sale (Aug 10-16)
    if m == 8 and 10 <= day <= 16:
        return 0.09
    # Festive Season / Big Billion & Great Indian Festival (Oct 1-14)
    if m == 10 and 1 <= day <= 14:
        return 0.14
    # Diwali Wave (Oct 28 - Nov 5)
    if (m == 10 and day >= 28) or (m == 11 and day <= 5):
        return 0.12
    # Late-November Cyber/Black-Friday-style Sale (Nov 24-30)
    if m == 11 and 24 <= day <= 30:
        return 0.08
    # Year-End Clearance (Dec 24-31)
    if m == 12 and day >= 24:
        return 0.08
    return 0.0


def _round_realistic_inr(raw_price: float, list_price: float) -> float:
    """Round synthetic INR prices cleanly while staying positive."""
    if list_price >= 20000:
        rounded = round(raw_price / 100.0) * 100.0 - 10.0 if raw_price > 1000 else raw_price
    elif list_price >= 2000:
        rounded = round(raw_price / 50.0) * 50.0 - 1.0 if raw_price > 500 else raw_price
    else:
        rounded = round(raw_price / 10.0) * 10.0 - 1.0 if raw_price > 100 else raw_price
    return max(99.0, float(round(rounded)))


def generate_rows(end_date: date | None = None, days: int = DAYS_HISTORY, seed: int = RANDOM_SEED):
    """Generate deterministic daily price rows for all 18 products ending on end_date."""
    rng = random.Random(seed)
    final_date = end_date or date.today()
    start_date = final_date - timedelta(days=days - 1)
    rows = []

    for product in CATALOGUE_PRODUCTS:
        pid = product["id"]
        dyn = CATEGORY_DYNAMICS.get(
            product["category"], {"annual_drift": -0.04, "volatility": 0.02, "sale_sensitivity": 1.0}
        )
        list_price = float(product["temp_max_price"])
        anchor_price = float(product["temp_current_price"])
        # Start two years earlier slightly adjusted for annual drift so series ends near anchor_price
        start_base = anchor_price / max(0.65, 1.0 + dyn["annual_drift"] * (days / 365.0))
        start_base = min(list_price * 0.96, max(anchor_price * 0.75, start_base))

        # Each product has 2 to 4 demo sellers
        seller_count = 2 + (pid % 3)
        product_sellers = DEMO_SELLERS[:seller_count]
        shock_state = 0.0
        phase = (pid * 0.7) % (2 * math.pi)

        for idx in range(days):
            current_date = start_date + timedelta(days=idx)
            progress = idx / max(1, days - 1)

            # 1. Long-term trend + subtle post-launch recovery curve
            trend_factor = 1.0 + dyn["annual_drift"] * (idx / 365.0)
            cycle_factor = 1.0 + 0.025 * math.sin(2 * math.pi * (idx / 90.0) + phase)

            # 2. Weekly pattern (small weekend dip Fri-Sun)
            weekday = current_date.weekday()
            weekly_factor = 0.985 if weekday >= 4 else 1.005

            # 3. Monthly pattern (slight dip mid-month)
            dom = current_date.day
            monthly_factor = 0.988 if 12 <= dom <= 19 else 1.004

            # 4. Indian sale calendar events
            sale_boost = _indian_sale_discount_boost(current_date) * dyn["sale_sensitivity"]
            sale_factor = max(0.75, 1.0 - sale_boost)

            # 5. Occasional stock-out spike or sudden flash drop (mean-reverting shock)
            shock_state *= 0.80
            if rng.random() < 0.015:
                shock_state += rng.choice([-0.06, 0.05, 0.07])

            # 6. Daily random noise
            noise = rng.gauss(0.0, dyn["volatility"] * 0.45)

            raw_price = (
                start_base
                * trend_factor
                * cycle_factor
                * weekly_factor
                * monthly_factor
                * sale_factor
                * (1.0 + shock_state + noise)
            )
            # Keep synthetic prices within a realistic floor/ceiling around list_price
            min_floor = max(99.0, anchor_price * 0.68)
            raw_price = max(min_floor, min(list_price * 0.99, raw_price))
            price_inr = _round_realistic_inr(raw_price, list_price)

            discount_pct = round(max(0.0, ((list_price - price_inr) / list_price) * 100.0), 1)
            seller = product_sellers[(idx + pid + (1 if sale_boost > 0 else 0)) % len(product_sellers)]

            # Demand correlates positively with discount & sale windows
            base_demand = 0.35 + (discount_pct / 100.0) * 1.1 + (0.22 if sale_boost > 0 else 0.0)
            demand_indicator = round(max(0.10, min(0.99, base_demand + rng.gauss(0.0, 0.05))), 2)

            rows.append(
                {
                    "product_id": pid,
                    "product_name": product["name"],
                    "brand": product["brand"],
                    "category": product["category"],
                    "date": current_date.isoformat(),
                    "price_inr": int(price_inr),
                    "discount_pct": discount_pct,
                    "seller": seller,
                    "demand_indicator": demand_indicator,
                    "data_source": "synthetic",
                }
            )

    return rows


def write_dataset_csv(output_path: Path = OUTPUT_CSV, end_date: date | None = None, days: int = DAYS_HISTORY):
    """Generate and write synthetic_price_history.csv and return rows."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    rows = generate_rows(end_date=end_date, days=days)
    with output_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return rows


def print_dataset_summary(rows):
    """Print shape, head, and per-category INR stats for verification."""
    print(f"Dataset shape: ({len(rows)}, {len(CSV_COLUMNS)})")
    print(f"Columns: {', '.join(CSV_COLUMNS)}")
    print("\nFirst 5 rows:")
    for row in rows[:5]:
        print(" ", row)

    by_cat = defaultdict(list)
    for row in rows:
        by_cat[row["category"]].append(row["price_inr"])

    print("\nPer-category INR stats:")
    for cat in sorted(by_cat):
        prices = by_cat[cat]
        avg_p = sum(prices) / len(prices)
        print(
            f"  {cat:18s} | rows={len(prices):4d} | "
            f"min=₹{min(prices):,.0f} | avg=₹{avg_p:,.0f} | max=₹{max(prices):,.0f}"
        )


if __name__ == "__main__":
    generated = write_dataset_csv()
    print(f"Saved synthetic dataset to {OUTPUT_CSV.as_posix()}")
    print_dataset_summary(generated)
