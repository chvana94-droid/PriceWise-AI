"""Product catalogue, product detail, and comparison routes."""

from flask import Blueprint, abort, render_template, request

from app.services.catalog_service import (
    SORT_OPTIONS,
    filter_and_sort_products,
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
    """Product Comparison page (implemented in Stage 9)."""
    return render_template(
        "coming_soon.html",
        page_title="Product Comparison",
        target_stage="Stage 9",
        description=(
            "Compare 2 to 4 products side by side across current INR price, "
            "historical minimum/average, 7/15/30-day ML forecasts, and recommendations."
        ),
    )
