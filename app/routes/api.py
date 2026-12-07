"""JSON API endpoints for charts, filters, wishlist, alerts, and health checks."""

from flask import Blueprint, jsonify, request

from app.services.catalog_service import filter_and_sort_products, get_product_by_id

api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.route("/health")
def health():
    """Basic health-check endpoint confirming the Flask app is running."""
    return jsonify({"status": "ok", "app": "PriceWise AI", "currency": "INR"}), 200


@api_bp.route("/products")
def list_products():
    """Return filtered, sorted, and paginated products as JSON."""
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    brand = request.args.get("brand", "").strip()
    min_price = request.args.get("min_price", "").strip()
    max_price = request.args.get("max_price", "").strip()
    sort = request.args.get("sort", "popularity").strip()
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 9, type=int)

    result = filter_and_sort_products(
        q=q,
        category=category,
        brand=brand,
        min_price=min_price,
        max_price=max_price,
        sort=sort,
        page=page,
        per_page=per_page,
    )

    if result["validation_error"]:
        return jsonify({"error": result["validation_error"], "status": 400}), 400

    return jsonify(
        {
            "products": result["items"],
            "total": result["total"],
            "page": result["page"],
            "per_page": result["per_page"],
            "total_pages": result["total_pages"],
            "sort": result["sort"],
            "currency": "INR",
        }
    ), 200


@api_bp.route("/products/<int:product_id>")
def get_product(product_id):
    """Return metadata for a single product in JSON format."""
    product = get_product_by_id(product_id)
    if product is None:
        return jsonify({"error": "Product not found", "status": 404}), 404
    return jsonify({"product": product, "currency": "INR"}), 200
