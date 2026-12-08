"""Catalogue query, PriceHistory aggregation, ML forecast summaries, filtering, and sorting."""

from collections import defaultdict
from datetime import timedelta
import math
import statistics

from sqlalchemy import func

from app.extensions import db
from app.ml.predict import (
    _confidence_from_bounds,
    load_test_actual_vs_predicted,
    predict_for_product,
)
from app.models import Prediction, PriceHistory, Product
from app.services.recommendation import recommend_for_product_view


SORT_OPTIONS = [
    ("popularity", "Most Popular (Sample)"),
    ("predicted_drop_desc", "Biggest Predicted Drop (%)"),
    ("price_asc", "Price: Low to High (₹)"),
    ("price_desc", "Price: High to Low (₹)"),
    ("discount_desc", "Highest Discount (%)"),
    ("rating_desc", "Highest Rating (Sample)"),
]

RANGE_DAYS_MAP = {
    "7D": 7,
    "30D": 30,
    "90D": 90,
    "6M": 180,
    "1Y": 365,
    "ALL": None,
}

DATA_SOURCE_LABELS = {
    "synthetic": "Synthetic Demo Data",
    "actual_import": "Actual Historical Data",
    "simulated_update": "Simulated Update (Demo)",
}


def data_source_badge_label(source_code: str) -> str:
    """Return user-facing data-honesty label for a PriceHistory.data_source tag."""
    return DATA_SOURCE_LABELS.get(source_code, "Synthetic Demo Data")


def _parse_non_negative_float(raw_value):
    """Parse an optional numeric filter string; return (float_or_none, error_or_none)."""
    if raw_value is None or str(raw_value).strip() == "":
        return None, None
    try:
        parsed = float(str(raw_value).strip())
    except ValueError:
        return None, "Price filters must be valid numbers in ₹."
    if parsed < 0:
        return None, "Price filters cannot be negative."
    return parsed, None


def _summarize_predictions(current_price: float, pred_rows: list) -> dict:
    """Summarize 7/15/30-day predictions into card chips and expected savings."""
    if not pred_rows or current_price <= 0:
        return {
            "has_predictions": False,
            "forecasts": {},
            "best_forecast_price": None,
            "best_forecast_horizon": None,
            "expected_drop_pct": 0.0,
            "expected_savings_inr": 0.0,
            "max_increase_pct": 0.0,
            "confidence_level": "Low",
            "is_fallback": True,
            "forecast_label": "Forecast unavailable",
            "forecast_chip_text": "No forecast yet",
            "forecast_badge_class": "badge-synthetic",
        }

    by_horizon = {}
    confidences = []
    any_fallback = False

    for row in pred_rows:
        h = int(row.horizon_days if hasattr(row, "horizon_days") else row["horizon_days"])
        pred_p = float(row.predicted_price_inr if hasattr(row, "predicted_price_inr") else row["predicted_price_inr"])
        low_p = float(row.lower_bound_inr if hasattr(row, "lower_bound_inr") else row["lower_bound_inr"])
        high_p = float(row.upper_bound_inr if hasattr(row, "upper_bound_inr") else row["upper_bound_inr"])
        t_date = row.target_date if hasattr(row, "target_date") else row["target_date"]
        m_name = row.model_name if hasattr(row, "model_name") else row["model_name"]
        m_ver = row.model_version if hasattr(row, "model_version") else row["model_version"]

        is_fb = m_ver == "fallback" or "fallback" in m_name.lower()
        any_fallback = any_fallback or is_fb
        conf = _confidence_from_bounds(pred_p, low_p, high_p, is_fallback=is_fb)
        confidences.append(conf)

        pct_vs_curr = round(((pred_p - current_price) / current_price) * 100.0, 1)
        by_horizon[h] = {
            "horizon_days": h,
            "target_date": t_date.isoformat() if hasattr(t_date, "isoformat") else str(t_date),
            "predicted_price_inr": round(pred_p, 2),
            "lower_bound_inr": round(low_p, 2),
            "upper_bound_inr": round(high_p, 2),
            "pct_change_vs_current": pct_vs_curr,
            "model_name": m_name,
            "model_version": m_ver,
            "confidence_level": conf,
            "is_fallback": is_fb,
        }

    ordered_horizons = sorted(by_horizon.values(), key=lambda x: x["predicted_price_inr"])
    best = ordered_horizons[0]
    highest = max(by_horizon.values(), key=lambda x: x["predicted_price_inr"])

    expected_drop_pct = round(((current_price - best["predicted_price_inr"]) / current_price) * 100.0, 1)
    expected_savings_inr = round(max(0.0, current_price - best["predicted_price_inr"]), 2)
    max_increase_pct = round(((highest["predicted_price_inr"] - current_price) / current_price) * 100.0, 1)

    if "Low" in confidences:
        overall_conf = "Low"
    elif "Medium" in confidences:
        overall_conf = "Medium"
    else:
        overall_conf = "High"

    if expected_drop_pct >= 2.0:
        forecast_label = "Possible Price Drop"
        chip_text = f"↓ {expected_drop_pct:.1f}% est. drop ({best['horizon_days']}d)"
        badge_cls = "badge-drop"
    elif max_increase_pct >= 2.0:
        forecast_label = "May Increase"
        chip_text = f"↑ May rise ~{max_increase_pct:.1f}%"
        badge_cls = "badge-up"
    else:
        forecast_label = "Stable"
        chip_text = "→ Stable forecast"
        badge_cls = "badge-caution"

    return {
        "has_predictions": True,
        "forecasts": by_horizon,
        "best_forecast_price": best["predicted_price_inr"],
        "best_forecast_horizon": best["horizon_days"],
        "expected_drop_pct": expected_drop_pct,
        "expected_savings_inr": expected_savings_inr,
        "max_increase_pct": max_increase_pct,
        "confidence_level": overall_conf,
        "is_fallback": any_fallback,
        "forecast_label": forecast_label,
        "forecast_chip_text": chip_text,
        "forecast_badge_class": badge_cls,
    }


def _compute_trends_from_recent(recent_rows_desc: list[PriceHistory]) -> tuple[float, float]:
    """Compute recent 7-day and 30-day % price trends from descending PriceHistory rows."""
    if len(recent_rows_desc) < 2:
        return 0.0, 0.0
    curr = float(recent_rows_desc[0].price_inr)
    ref_7 = float(recent_rows_desc[min(7, len(recent_rows_desc) - 1)].price_inr)
    ref_30 = float(recent_rows_desc[min(30, len(recent_rows_desc) - 1)].price_inr)
    t7 = round(((curr - ref_7) / ref_7) * 100.0, 1) if ref_7 > 0 else 0.0
    t30 = round(((curr - ref_30) / ref_30) * 100.0, 1) if ref_30 > 0 else 0.0
    return t7, t30


def _compute_product_metrics(
    product: Product,
    stats_row,
    latest_row: PriceHistory | None,
    prev_row: PriceHistory | None,
    pred_rows: list | None = None,
    trend_7d_pct: float = 0.0,
    trend_30d_pct: float = 0.0,
) -> dict:
    """Build a product display dictionary from PriceHistory, Prediction, and Recommendation."""
    if latest_row is None or stats_row is None:
        current_price = 0.0
        previous_price = 0.0
        discount_pct = 0
        min_price = 0.0
        max_price = 0.0
        avg_price = 0.0
        data_source = "synthetic"
        latest_date = None
        latest_seller = "PriceWise Demo Store A"
    else:
        current_price = float(latest_row.price_inr)
        previous_price = float(prev_row.price_inr) if prev_row else current_price
        discount_pct = int(round(latest_row.discount_pct))
        min_price = float(stats_row.min_price)
        max_price = float(stats_row.max_price)
        avg_price = round(float(stats_row.avg_price), 2)
        data_source = latest_row.data_source
        latest_date = latest_row.date.isoformat()
        latest_seller = latest_row.seller

    change_pct = (
        round(((current_price - previous_price) / previous_price) * 100.0, 1)
        if previous_price > 0
        else 0.0
    )

    pred_summary = _summarize_predictions(current_price, pred_rows or [])

    product_view = {
        "id": product.id,
        "sku": product.sku,
        "name": product.name,
        "brand": product.brand,
        "category": product.category,
        "image_path": product.image_path,
        "description": product.description,
        "rating_sample": product.rating_sample,
        "popularity_sample": product.popularity_sample,
        "current_price": current_price,
        "previous_price": previous_price,
        "discount_pct": discount_pct,
        "change_pct": change_pct,
        "min_price": min_price,
        "max_price": max_price,
        "avg_price": avg_price,
        "latest_date": latest_date,
        "latest_seller": latest_seller,
        "data_source": data_source,
        "data_source_label": data_source_badge_label(data_source),
        **pred_summary,
    }
    product_view["recommendation"] = recommend_for_product_view(
        product_view, trend_7d_pct=trend_7d_pct, trend_30d_pct=trend_30d_pct
    )
    return product_view


def get_all_products_with_metrics() -> list[dict]:
    """Load all active products and compute PriceHistory + Prediction metrics."""
    products = Product.query.filter_by(is_active=True).order_by(Product.id.asc()).all()
    if not products:
        return []

    agg_rows = (
        db.session.query(
            PriceHistory.product_id,
            func.min(PriceHistory.price_inr).label("min_price"),
            func.max(PriceHistory.price_inr).label("max_price"),
            func.avg(PriceHistory.price_inr).label("avg_price"),
        )
        .group_by(PriceHistory.product_id)
        .all()
    )
    stats_by_pid = {row.product_id: row for row in agg_rows}

    all_recent = (
        PriceHistory.query.order_by(PriceHistory.product_id.asc(), PriceHistory.date.desc())
        .all()
    )
    recent_by_pid = defaultdict(list)
    for row in all_recent:
        if len(recent_by_pid[row.product_id]) < 31:
            recent_by_pid[row.product_id].append(row)

    all_preds = Prediction.query.order_by(Prediction.product_id.asc(), Prediction.horizon_days.asc()).all()
    preds_by_pid = defaultdict(list)
    for p in all_preds:
        preds_by_pid[p.product_id].append(p)

    results = []
    for product in products:
        rec = recent_by_pid.get(product.id, [])
        latest_row = rec[0] if len(rec) >= 1 else None
        prev_row = rec[1] if len(rec) >= 2 else None
        t7, t30 = _compute_trends_from_recent(rec)
        results.append(
            _compute_product_metrics(
                product,
                stats_by_pid.get(product.id),
                latest_row,
                prev_row,
                preds_by_pid.get(product.id, []),
                trend_7d_pct=t7,
                trend_30d_pct=t30,
            )
        )
    return results


def get_filter_options():
    """Return sorted unique categories and brands from the Product table."""
    rows = db.session.query(Product.category, Product.brand).filter_by(is_active=True).all()
    categories = sorted({r.category for r in rows})
    brands = sorted({r.brand for r in rows})
    return categories, brands


def filter_and_sort_products(
    q="",
    category="",
    brand="",
    min_price=None,
    max_price=None,
    sort="popularity",
    page=1,
    per_page=9,
):
    """Filter, sort, and paginate database catalogue items server-side."""
    items = get_all_products_with_metrics()

    query_text = (q or "").strip().lower()
    cat_filter = (category or "").strip()
    brand_filter = (brand or "").strip()
    sort_key = sort if sort in {opt[0] for opt in SORT_OPTIONS} else "popularity"

    min_val, min_err = _parse_non_negative_float(min_price)
    max_val, max_err = _parse_non_negative_float(max_price)
    validation_error = min_err or max_err

    if not validation_error and min_val is not None and max_val is not None and min_val > max_val:
        validation_error = "Minimum price cannot exceed maximum price."

    filtered = []
    for item in items:
        if query_text:
            haystack = " ".join(
                [item["name"], item["brand"], item["category"], item["description"], item["sku"]]
            ).lower()
            if query_text not in haystack:
                continue
        if cat_filter and item["category"].lower() != cat_filter.lower():
            continue
        if brand_filter and item["brand"].lower() != brand_filter.lower():
            continue
        if not validation_error:
            if min_val is not None and item["current_price"] < min_val:
                continue
            if max_val is not None and item["current_price"] > max_val:
                continue
        filtered.append(item)

    if sort_key == "predicted_drop_desc":
        filtered.sort(key=lambda x: (-x["expected_drop_pct"], -x["popularity_sample"], x["id"]))
    elif sort_key == "price_asc":
        filtered.sort(key=lambda x: (x["current_price"], x["id"]))
    elif sort_key == "price_desc":
        filtered.sort(key=lambda x: (-x["current_price"], x["id"]))
    elif sort_key == "discount_desc":
        filtered.sort(key=lambda x: (-x["discount_pct"], -x["popularity_sample"], x["id"]))
    elif sort_key == "rating_desc":
        filtered.sort(key=lambda x: (-x["rating_sample"], -x["popularity_sample"], x["id"]))
    else:
        filtered.sort(key=lambda x: (-x["popularity_sample"], x["id"]))

    total = len(filtered)
    per_page = max(1, min(int(per_page), 48))
    total_pages = max(1, math.ceil(total / per_page))

    try:
        current_page = max(1, min(int(page), total_pages))
    except (TypeError, ValueError):
        current_page = 1

    start_idx = (current_page - 1) * per_page
    end_idx = min(start_idx + per_page, total)

    return {
        "items": filtered[start_idx:end_idx],
        "total": total,
        "page": current_page,
        "per_page": per_page,
        "total_pages": total_pages,
        "display_start": start_idx + 1 if total > 0 else 0,
        "display_end": end_idx,
        "sort": sort_key,
        "validation_error": validation_error,
    }


def get_product_by_id(product_id: int) -> dict | None:
    """Look up a single product and compute PriceHistory + Prediction metrics."""
    product = db.session.get(Product, product_id)
    if product is None or not product.is_active:
        return None

    stats_row = (
        db.session.query(
            func.min(PriceHistory.price_inr).label("min_price"),
            func.max(PriceHistory.price_inr).label("max_price"),
            func.avg(PriceHistory.price_inr).label("avg_price"),
        )
        .filter(PriceHistory.product_id == product_id)
        .first()
    )
    recent = (
        PriceHistory.query.filter_by(product_id=product_id)
        .order_by(PriceHistory.date.desc())
        .limit(31)
        .all()
    )
    latest_row = recent[0] if len(recent) >= 1 else None
    prev_row = recent[1] if len(recent) >= 2 else None
    t7, t30 = _compute_trends_from_recent(recent)

    pred_rows = (
        Prediction.query.filter_by(product_id=product_id)
        .order_by(Prediction.horizon_days.asc())
        .all()
    )
    # On-demand inference fallback if Prediction table has not been populated yet
    if not pred_rows and latest_row is not None:
        all_hist = (
            PriceHistory.query.filter_by(product_id=product_id)
            .order_by(PriceHistory.date.asc())
            .all()
        )
        pred_rows = predict_for_product(product, all_hist)

    return _compute_product_metrics(
        product, stats_row, latest_row, prev_row, pred_rows, trend_7d_pct=t7, trend_30d_pct=t30
    )


def get_best_deals(limit: int = 6) -> list[dict]:
    """Return products recommended as GOOD DEAL (or lowest ratio vs historical avg)."""
    items = get_all_products_with_metrics()
    good_deals = [p for p in items if p["recommendation"]["label"] == "GOOD DEAL"]
    if len(good_deals) < limit:
        remaining = [p for p in items if p["recommendation"]["label"] != "GOOD DEAL"]
        remaining.sort(key=lambda p: (-p["discount_pct"], p["current_price"] / max(1.0, p["avg_price"])))
        good_deals.sort(key=lambda p: (-p["discount_pct"], p["current_price"] / max(1.0, p["avg_price"])))
        return (good_deals + remaining)[:limit]
    good_deals.sort(key=lambda p: (-p["discount_pct"], p["current_price"] / max(1.0, p["avg_price"])))
    return good_deals[:limit]


def get_likely_cheaper_products(limit: int = 6) -> list[dict]:
    """Return products most likely to drop in price based on ML forecasts."""
    items = get_all_products_with_metrics()
    wait_items = [p for p in items if p["recommendation"]["label"] == "WAIT FOR PRICE DROP"]
    others = [p for p in items if p["recommendation"]["label"] != "WAIT FOR PRICE DROP"]
    wait_items.sort(key=lambda p: (-p["expected_drop_pct"], -p["expected_savings_inr"]))
    others.sort(key=lambda p: (-p["expected_drop_pct"], -p["expected_savings_inr"]))
    return (wait_items + others)[:limit]


def get_related_products(product: dict, limit: int = 3) -> list[dict]:
    """Return related products from the same category first, then closest in price."""
    all_items = [item for item in get_all_products_with_metrics() if item["id"] != product["id"]]
    same_cat = [item for item in all_items if item["category"] == product["category"]]
    others = [item for item in all_items if item["category"] != product["category"]]
    others.sort(key=lambda item: abs(item["current_price"] - product["current_price"]))
    return (same_cat + others)[:limit]


def get_product_history_series(product_id: int, range_key: str = "90D") -> tuple[dict | None, str | None]:
    """Return historical series, range stats, and monthly seasonal averages for charts."""
    product = db.session.get(Product, product_id)
    if product is None or not product.is_active:
        return None, "Product not found."

    normalized_range = (range_key or "90D").strip().upper()
    if normalized_range not in RANGE_DAYS_MAP:
        return None, "Invalid range parameter. Use 7D, 30D, 90D, 6M, 1Y, or ALL."

    all_rows = (
        PriceHistory.query.filter_by(product_id=product_id)
        .order_by(PriceHistory.date.asc())
        .all()
    )
    if not all_rows:
        return {
            "product_id": product_id,
            "product_name": product.name,
            "range": normalized_range,
            "dates": [],
            "prices": [],
            "discounts": [],
            "sellers": [],
            "data_sources": [],
            "data_source_label": "Synthetic Demo Data",
            "stats": {},
            "monthly_avg": [],
        }, None

    days_limit = RANGE_DAYS_MAP[normalized_range]
    if days_limit is not None:
        cutoff = all_rows[-1].date - timedelta(days=days_limit - 1)
        rows = [r for r in all_rows if r.date >= cutoff]
    else:
        rows = all_rows

    prices = [float(r.price_inr) for r in rows]
    avg_p = sum(prices) / len(prices)
    start_p = prices[0]
    end_p = prices[-1]
    prev_p = prices[-2] if len(prices) >= 2 else end_p
    period_change_pct = round(((end_p - start_p) / start_p) * 100.0, 2) if start_p > 0 else 0.0
    daily_change_pct = round(((end_p - prev_p) / prev_p) * 100.0, 2) if prev_p > 0 else 0.0
    volatility_inr = round(statistics.pstdev(prices), 2) if len(prices) > 1 else 0.0
    volatility_pct = round((volatility_inr / avg_p) * 100.0, 2) if avg_p > 0 else 0.0

    by_month = defaultdict(list)
    for row in all_rows:
        by_month[row.date.strftime("%Y-%m")].append(float(row.price_inr))
    month_keys = sorted(by_month.keys())[-12:]
    monthly_avg = [
        {"month": mk, "avg_price": round(sum(by_month[mk]) / len(by_month[mk]), 2)}
        for mk in month_keys
    ]

    latest_source = rows[-1].data_source
    has_actual = any(r.data_source == "actual_import" for r in rows)
    has_simulated = any(r.data_source == "simulated_update" for r in rows)
    if latest_source == "simulated_update" or has_simulated:
        source_label = (
            "Simulated Update (Demo) + Synthetic"
            if any(r.data_source == "synthetic" for r in rows)
            else "Simulated Update (Demo)"
        )
    elif latest_source == "actual_import" and not any(r.data_source == "synthetic" for r in rows):
        source_label = "Actual Historical Data"
    elif has_actual:
        source_label = "Mixed: Actual Import + Synthetic Demo Data"
    else:
        source_label = "Synthetic Demo Data"

    return {
        "product_id": product.id,
        "product_name": product.name,
        "sku": product.sku,
        "range": normalized_range,
        "dates": [r.date.isoformat() for r in rows],
        "prices": prices,
        "discounts": [float(r.discount_pct) for r in rows],
        "sellers": [r.seller for r in rows],
        "data_sources": [r.data_source for r in rows],
        "data_source_label": source_label,
        "stats": {
            "count": len(rows),
            "current_price": end_p,
            "previous_price": prev_p,
            "start_price": start_p,
            "min_price": min(prices),
            "max_price": max(prices),
            "avg_price": round(avg_p, 2),
            "period_change_pct": period_change_pct,
            "daily_change_pct": daily_change_pct,
            "volatility_inr": volatility_inr,
            "volatility_pct": volatility_pct,
        },
        "monthly_avg": monthly_avg,
    }, None


def get_product_forecast_payload(product_id: int, test_horizon: int = 15) -> tuple[dict | None, str | None]:
    """Return 7/15/30-day ML forecast payload + untouched test Actual-vs-Predicted series."""
    product_view = get_product_by_id(product_id)
    if product_view is None:
        return None, "Product not found."

    if test_horizon not in (7, 15, 30):
        return None, "Invalid test_horizon. Choose 7, 15, or 30."

    forecasts_list = [
        product_view["forecasts"][h]
        for h in sorted(product_view["forecasts"].keys())
    ]

    # Build chart-ready future points anchored on the latest historical date & price
    chart_dates = []
    chart_predicted = []
    chart_lower = []
    chart_upper = []

    if product_view["latest_date"] and forecasts_list:
        chart_dates.append(product_view["latest_date"])
        chart_predicted.append(product_view["current_price"])
        chart_lower.append(product_view["current_price"])
        chart_upper.append(product_view["current_price"])
        for f in forecasts_list:
            chart_dates.append(f["target_date"])
            chart_predicted.append(f["predicted_price_inr"])
            chart_lower.append(f["lower_bound_inr"])
            chart_upper.append(f["upper_bound_inr"])

    test_eval = load_test_actual_vs_predicted(product_id, horizon_days=test_horizon)

    return {
        "product_id": product_view["id"],
        "product_name": product_view["name"],
        "sku": product_view["sku"],
        "currency": "INR",
        "current_price": product_view["current_price"],
        "latest_date": product_view["latest_date"],
        "forecasts": forecasts_list,
        "summary": {
            "best_forecast_price": product_view["best_forecast_price"],
            "best_forecast_horizon": product_view["best_forecast_horizon"],
            "expected_drop_pct": product_view["expected_drop_pct"],
            "expected_savings_inr": product_view["expected_savings_inr"],
            "confidence_level": product_view["confidence_level"],
            "is_fallback": product_view["is_fallback"],
            "forecast_label": product_view["forecast_label"],
            "forecast_chip_text": product_view["forecast_chip_text"],
        },
        "forecast_series": {
            "dates": chart_dates,
            "predicted": chart_predicted,
            "lower": chart_lower,
            "upper": chart_upper,
        },
        "test_evaluation": {
            "horizon_days": test_horizon,
            **(test_eval or {"dates": [], "actual_inr": [], "predicted_inr": []}),
        },
        "recommendation": product_view["recommendation"],
        "disclaimer": "ML Forecast — estimate, not guaranteed.",
    }, None
