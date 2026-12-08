"""Leakage-safe feature engineering for e-commerce price drop forecasting.

Beginner ML Concept — What is a Feature?
A feature is a measurable clue (number) computed ONLY from data available on or before
today (time t) that helps the model estimate future prices at time t + h.

Beginner ML Concept — What is Data Leakage?
Data leakage happens if future information accidentally sneaks into today's features
(for example, using tomorrow's price or a full-dataset average). That makes test
scores look unrealistically good during training and fail in real life. Every lag,
rolling window, and expanding stat below uses only past-and-present rows per product.
"""

from datetime import date
import numpy as np
import pandas as pd


# Fixed list of all 15 catalogue categories so one-hot columns are identical
# during both training and live inference.
KNOWN_CATEGORIES = [
    "Beauty",
    "Cameras",
    "Gaming",
    "Handbags",
    "Headphones",
    "Home Appliances",
    "Laptops",
    "Men's Clothing",
    "Shoes & Footwear",
    "Smartphones",
    "Smartwatches",
    "Sports",
    "Tablets",
    "Televisions",
    "Women's Dresses",
]

# Fixed Indian e-commerce sale dates (month, day) used to measure distance to upcoming sales.
INDIAN_SALE_ANCHORS = [
    (1, 23),   # Republic Day Sale
    (5, 14),   # Summer Sale
    (8, 13),   # Independence Day Sale
    (10, 8),   # Festive Big Billion / Great Indian Festival
    (11, 2),   # Diwali Sale Window
    (11, 27),  # Late-November Sale
    (12, 27),  # Year-End Sale
]


def _days_to_nearest_sale(d: date) -> int:
    """Return number of days from date d to the nearest fixed Indian sale anchor."""
    best = 365
    for year_offset in (-1, 0, 1):
        yr = d.year + year_offset
        for m, day in INDIAN_SALE_ANCHORS:
            try:
                anchor = date(yr, m, day)
            except ValueError:
                continue
            diff = abs((anchor - d).days)
            if diff < best:
                best = diff
    return best


def _is_festive_season(d: date) -> int:
    """Return 1 during major Indian festive/sale months (Oct-Nov or Jan/Aug sale weeks)."""
    if d.month in (10, 11):
        return 1
    if (d.month == 1 and 18 <= d.day <= 27) or (d.month == 8 and 9 <= d.day <= 17):
        return 1
    return 0


def build_features(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Compute strictly backward-looking ML features grouped per product.

    Expects columns: product_id, category, date, price_inr, discount_pct, demand_indicator.
    Returns (featured_dataframe, feature_column_names).
    """
    work = df.copy()
    work["date"] = pd.to_datetime(work["date"])
    work = work.sort_values(["product_id", "date"]).reset_index(drop=True)

    grouped = work.groupby("product_id", group_keys=False)

    # 1. Lag prices: prices from 1, 2, 3, 7, 14, and 30 days ago (.shift(k) looks ONLY backward)
    for lag in (1, 2, 3, 7, 14, 30):
        work[f"lag_{lag}"] = grouped["price_inr"].shift(lag)

    # 2. Recent price changes (in INR and percentage)
    work["change_1d_inr"] = work["price_inr"] - work["lag_1"]
    work["change_1d_pct"] = (work["price_inr"] - work["lag_1"]) / work["lag_1"].replace(0, np.nan)
    work["change_7d_pct"] = (work["price_inr"] - work["lag_7"]) / work["lag_7"].replace(0, np.nan)
    work["change_30d_pct"] = (work["price_inr"] - work["lag_30"]) / work["lag_30"].replace(0, np.nan)

    # Convert lag prices into ratios relative to current price so global models
    # work equally well for ₹500 beauty items and ₹90,000 laptops.
    for lag in (1, 2, 3, 7, 14, 30):
        work[f"lag_{lag}_ratio"] = work[f"lag_{lag}"] / work["price_inr"].replace(0, np.nan)

    # 3. Rolling statistics over 7, 14, and 30 days (computed strictly up to time t)
    for win in (7, 14, 30):
        roll_mean = grouped["price_inr"].transform(lambda s: s.rolling(win, min_periods=1).mean())
        roll_std = grouped["price_inr"].transform(lambda s: s.rolling(win, min_periods=1).std().fillna(0.0))
        roll_min = grouped["price_inr"].transform(lambda s: s.rolling(win, min_periods=1).min())
        roll_max = grouped["price_inr"].transform(lambda s: s.rolling(win, min_periods=1).max())

        work[f"roll_mean_{win}_ratio"] = roll_mean / work["price_inr"].replace(0, np.nan)
        work[f"roll_std_{win}_pct"] = roll_std / work["price_inr"].replace(0, np.nan)
        work[f"roll_min_{win}_ratio"] = roll_min / work["price_inr"].replace(0, np.nan)
        work[f"roll_max_{win}_ratio"] = roll_max / work["price_inr"].replace(0, np.nan)

    # 4. Expanding historical min/max/avg up to time t (never looks ahead!)
    exp_avg = grouped["price_inr"].transform(lambda s: s.expanding(min_periods=1).mean())
    exp_min = grouped["price_inr"].transform(lambda s: s.expanding(min_periods=1).min())
    exp_max = grouped["price_inr"].transform(lambda s: s.expanding(min_periods=1).max())

    work["price_to_hist_avg"] = work["price_inr"] / exp_avg.replace(0, np.nan)
    work["price_to_hist_min"] = work["price_inr"] / exp_min.replace(0, np.nan)
    work["price_to_hist_max"] = work["price_inr"] / exp_max.replace(0, np.nan)
    work["log_price_inr"] = np.log1p(work["price_inr"].clip(lower=0))

    # 5. Discount & demand signals (current + 7-day rolling averages)
    work["discount_pct"] = work["discount_pct"].astype(float)
    work["demand_indicator"] = work["demand_indicator"].astype(float)
    work["discount_roll_7"] = grouped["discount_pct"].transform(lambda s: s.rolling(7, min_periods=1).mean())
    work["demand_roll_7"] = grouped["demand_indicator"].transform(lambda s: s.rolling(7, min_periods=1).mean())

    # 6. Calendar & Indian sale seasonality features
    dt_series = work["date"].dt
    work["day_of_week"] = dt_series.day_of_week
    work["day_of_month"] = dt_series.day
    work["month"] = dt_series.month
    work["week_of_year"] = dt_series.isocalendar().week.astype(int)
    work["is_weekend"] = (work["day_of_week"] >= 5).astype(int)

    py_dates = dt_series.date
    work["days_to_nearest_sale"] = [_days_to_nearest_sale(d) for d in py_dates]
    work["is_festive_season"] = [_is_festive_season(d) for d in py_dates]

    # 7. Deterministic category one-hot encoding
    category_cols = []
    for cat in KNOWN_CATEGORIES:
        col_name = "cat_" + cat.lower().replace(" ", "_").replace("'", "").replace("&", "and")
        work[col_name] = (work["category"] == cat).astype(int)
        category_cols.append(col_name)

    feature_cols = [
        "log_price_inr",
        "change_1d_inr",
        "change_1d_pct",
        "change_7d_pct",
        "change_30d_pct",
        "lag_1_ratio",
        "lag_2_ratio",
        "lag_3_ratio",
        "lag_7_ratio",
        "lag_14_ratio",
        "lag_30_ratio",
        "roll_mean_7_ratio",
        "roll_std_7_pct",
        "roll_min_7_ratio",
        "roll_max_7_ratio",
        "roll_mean_14_ratio",
        "roll_std_14_pct",
        "roll_min_14_ratio",
        "roll_max_14_ratio",
        "roll_mean_30_ratio",
        "roll_std_30_pct",
        "roll_min_30_ratio",
        "roll_max_30_ratio",
        "price_to_hist_avg",
        "price_to_hist_min",
        "price_to_hist_max",
        "discount_pct",
        "discount_roll_7",
        "demand_indicator",
        "demand_roll_7",
        "day_of_week",
        "day_of_month",
        "month",
        "week_of_year",
        "is_weekend",
        "days_to_nearest_sale",
        "is_festive_season",
    ] + category_cols

    return work, feature_cols


def add_horizon_target(featured_df: pd.DataFrame, horizon_days: int) -> pd.DataFrame:
    """Attach future target price `target_price_inr` and relative change `target_pct`.

    Uses `.shift(-horizon_days)` grouped per product ONLY to create the supervised
    label y; never include these target columns inside feature_cols.
    """
    df = featured_df.copy()
    grouped = df.groupby("product_id", group_keys=False)
    df["target_price_inr"] = grouped["price_inr"].shift(-horizon_days)
    df["target_pct"] = (df["target_price_inr"] - df["price_inr"]) / df["price_inr"].replace(0, np.nan)
    return df
