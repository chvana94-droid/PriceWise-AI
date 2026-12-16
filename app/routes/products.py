"""Product catalogue, product detail, and comparison routes."""

from flask import Blueprint, abort, render_template, request

from app.services.catalog_service import (
    SORT_OPTIONS,
    filter_and_sort_products,
    get_all_products_with_metrics,
    get_filter_options,
    get_product_by_id,
    get_related_products,
)

products_bp = Blueprint("products", __name__)


@products_bp.route("/catalogue")
def catalogue():
    """Render the searchable, filterable, sortable, paginated product catalogue."""
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    brand = request.args.get("brand", "").strip()
    min_price = request.args.get("min_price", "").strip()
    max_price = request.args.get("max_price", "").strip()
    sort = request.args.get("sort", "popularity").strip()
    page = request.args.get("page", 1, type=int)

    result = filter_and_sort_products(
        q=q,
        category=category,
        brand=brand,
        min_price=min_price,
        max_price=max_price,
        sort=sort,
        page=page,
        per_page=9,
    )
    categories, brands = get_filter_options()

    return render_template(
        "catalogue.html",
        products=result["items"],
        result=result,
        categories=categories,
        brands=brands,
        sort_options=SORT_OPTIONS,
        filters={
            "q": q,
            "category": category,
            "brand": brand,
            "min_price": min_price,
            "max_price": max_price,
            "sort": result["sort"],
        },
    )


@products_bp.route("/products/<int:product_id>")
def detail(product_id):
    """Render the detailed view for a single demo product."""
    product = get_product_by_id(product_id)
    if product is None:
        abort(404)

    related_products = get_related_products(product, limit=3)
    return render_template(
        "product_detail.html",
        product=product,
        related_products=related_products,
    )


@products_bp.route("/compare")
def compare():
    """Compare 2 to 4 products side by side across INR metrics, forecasts, and recommendations."""
    all_products = get_all_products_with_metrics()
    by_id = {p["id"]: p for p in all_products}

    raw_ids = request.args.getlist("ids")
    selected_ids = []
    for raw in raw_ids:
        try:
            pid = int(raw)
        except (TypeError, ValueError):
            continue
        if pid in by_id and pid not in selected_ids:
            selected_ids.append(pid)

    validation_error = None
    if not raw_ids:
        selected_ids = [p["id"] for p in all_products[:3]]
    elif len(selected_ids) < 2:
        validation_error = "Please select at least 2 products to compare (showing default selection)."
        for p in all_products:
            if p["id"] not in selected_ids:
                selected_ids.append(p["id"])
            if len(selected_ids) >= 2:
                break
    elif len(selected_ids) > 4:
        validation_error = "You can compare up to 4 products at a time; showing the first 4 selected."
        selected_ids = selected_ids[:4]

    compared = [by_id[pid] for pid in selected_ids if pid in by_id]
    best_value_id = None
    biggest_drop_id = None
    if compared:
        best_value_id = min(
            compared,
            key=lambda p: p["current_price"] / max(1.0, p["avg_price"]),
        )["id"]
        biggest_drop_id = max(
            compared,
            key=lambda p: (p["expected_drop_pct"], p["expected_savings_inr"]),
        )["id"]

    return render_template(
        "compare.html",
        all_products=all_products,
        compared=compared,
        selected_ids=selected_ids,
        best_value_id=best_value_id,
        biggest_drop_id=biggest_drop_id,
        validation_error=validation_error,
    )
