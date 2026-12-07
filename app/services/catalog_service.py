"""Catalogue query, filtering, sorting, and pagination helpers.

In Stage 2, this service reads the 18-product metadata list from scripts/seed_products.py.
In Stage 3, it will read from SQLite Product and PriceHistory models seamlessly.
"""

import math
from scripts.seed_products import get_stage2_catalogue


SORT_OPTIONS = [
    ("popularity", "Most Popular (Sample)"),
    ("price_asc", "Price: Low to High (₹)"),
    ("price_desc", "Price: High to Low (₹)"),
    ("discount_desc", "Highest Discount (%)"),
    ("rating_desc", "Highest Rating (Sample)"),
]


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


def get_filter_options():
    """Return sorted unique categories and brands across the catalogue."""
    items = get_stage2_catalogue()
    categories = sorted({item["category"] for item in items})
    brands = sorted({item["brand"] for item in items})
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
    """Filter, sort, and paginate catalogue items server-side."""
    items = get_stage2_catalogue()

    query_text = (q or "").strip().lower()
    cat_filter = (category or "").strip()
    brand_filter = (brand or "").strip()
    sort_key = sort if sort in {opt[0] for opt in SORT_OPTIONS} else "popularity"

    min_val, min_err = _parse_non_negative_float(min_price)
    max_val, max_err = _parse_non_negative_float(max_price)
    validation_error = min_err or max_err

    if not validation_error and min_val is not None and max_val is not None and min_val > max_val:
        validation_error = "Minimum price cannot exceed maximum price."

    # Apply filters only if price bounds are valid (or skip invalid bound safely)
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

    # Sort deterministically
    if sort_key == "price_asc":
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
    page_items = filtered[start_idx:end_idx]

    return {
        "items": page_items,
        "total": total,
        "page": current_page,
        "per_page": per_page,
        "total_pages": total_pages,
        "display_start": start_idx + 1 if total > 0 else 0,
        "display_end": end_idx,
        "sort": sort_key,
        "validation_error": validation_error,
    }


def get_product_by_id(product_id):
    """Look up one product by integer ID; return None if missing."""
    for item in get_stage2_catalogue():
        if item["id"] == product_id:
            return item
    return None


def get_related_products(product, limit=4):
    """Return related products from the same category first, then closest in price."""
    all_items = [item for item in get_stage2_catalogue() if item["id"] != product["id"]]
    same_cat = [item for item in all_items if item["category"] == product["category"]]
    others = [item for item in all_items if item["category"] != product["category"]]
    others.sort(key=lambda item: abs(item["current_price"] - product["current_price"]))
    return (same_cat + others)[:limit]
