"""JSON API endpoints for products, historical prices, charts, and health checks."""

import json
from pathlib import Path
from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models import ModelPerformance, Product, Wishlist
from app.services.catalog_service import (
    filter_and_sort_products,
    get_product_by_id,
    get_product_forecast_payload,
    get_product_history_series,
)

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
    """Return metadata and computed PriceHistory metrics for one product."""
    product = get_product_by_id(product_id)
    if product is None:
        return jsonify({"error": "Product not found", "status": 404}), 404
    return jsonify({"product": product, "currency": "INR"}), 200


@api_bp.route("/products/<int:product_id>/history")
def get_product_history(product_id):
    """Return historical INR prices, stats, and seasonal monthly averages."""
    range_key = request.args.get("range", "90D").strip().upper()
    payload, error_msg = get_product_history_series(product_id, range_key=range_key)
    if error_msg == "Product not found.":
        return jsonify({"error": error_msg, "status": 404}), 404
    if error_msg:
        return jsonify({"error": error_msg, "status": 400}), 400
    payload["currency"] = "INR"
    return jsonify(payload), 200


@api_bp.route("/products/<int:product_id>/forecast")
def get_product_forecast(product_id):
    """Return 7/15/30-day ML forecasts, confidence bands, and test evaluation series."""
    test_horizon = request.args.get("test_horizon", 15, type=int)
    payload, error_msg = get_product_forecast_payload(product_id, test_horizon=test_horizon)
    if error_msg == "Product not found.":
        return jsonify({"error": error_msg, "status": 404}), 404
    if error_msg:
        return jsonify({"error": error_msg, "status": 400}), 400
    return jsonify(payload), 200


@api_bp.route("/model-performance")
def model_performance():
    """Return ML model evaluation metrics (MAE, RMSE, MAPE) and feature importances."""
    rows = (
        ModelPerformance.query.order_by(
            ModelPerformance.horizon_days.asc(), ModelPerformance.rmse.asc()
        ).all()
    )
    meta_path = Path(__file__).resolve().parent.parent / "ml" / "saved_models" / "metadata.json"
    metadata = {}
    if meta_path.is_file():
        metadata = json.loads(meta_path.read_text(encoding="utf-8"))

    return jsonify(
        {
            "currency": "INR",
            "model_version": metadata.get("model_version", "v1.0"),
            "trained_at": metadata.get("trained_at"),
            "lstm_available": metadata.get("lstm_available", False),
            "lstm_status": metadata.get("lstm_status", "Not available (TensorFlow not installed)"),
            "feature_importances": metadata.get("feature_importances", {}),
            "metrics": [
                {
                    "model_name": r.model_name,
                    "horizon_days": r.horizon_days,
                    "mae": r.mae,
                    "rmse": r.rmse,
                    "mape": r.mape,
                    "train_rows": r.train_rows,
                    "val_rows": r.val_rows,
                    "test_rows": r.test_rows,
                    "is_best": r.is_best,
                    "model_version": r.model_version,
                }
                for r in rows
            ],
        }
    ), 200


@api_bp.route("/wishlist/toggle", methods=["POST"])
@login_required
def toggle_wishlist_api():
    """Toggle a product in the authenticated user's wishlist via AJAX."""
    payload = request.get_json(silent=True) or request.form
    raw_pid = payload.get("product_id")
    try:
        product_id = int(raw_pid)
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid product_id.", "status": 400}), 400

    product = db.session.get(Product, product_id)
    if product is None or not product.is_active:
        return jsonify({"error": "Product not found.", "status": 404}), 404

    existing = Wishlist.query.filter_by(user_id=current_user.id, product_id=product_id).first()
    try:
        if existing:
            db.session.delete(existing)
            in_wishlist = False
            msg = f"Removed '{product.name}' from your wishlist."
        else:
            db.session.add(Wishlist(user_id=current_user.id, product_id=product_id, is_tracked=True))
            in_wishlist = True
            msg = f"Saved '{product.name}' to your wishlist."
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error updating wishlist.", "status": 500}), 500

    count = Wishlist.query.filter_by(user_id=current_user.id).count()
    return jsonify(
        {
            "status": "ok",
            "product_id": product_id,
            "in_wishlist": in_wishlist,
            "wishlist_count": count,
            "message": msg,
        }
    ), 200
