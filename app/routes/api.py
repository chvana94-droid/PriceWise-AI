"""JSON API endpoints for charts, filters, wishlist, alerts, and health checks."""

from flask import Blueprint, jsonify

api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.route("/health")
def health():
    """Basic health-check endpoint confirming the Flask app is running."""
    return jsonify({"status": "ok", "app": "PriceWise AI", "currency": "INR"}), 200
