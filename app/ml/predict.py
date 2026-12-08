"""ML inference module for 7, 15, and 30-day INR price forecasting.

Loads saved joblib models + residual quantiles from app/ml/saved_models/ without
retraining on app startup. Falls back safely to a moving-average estimate if
models are missing or historical data is too short.
"""

from datetime import date, datetime, timedelta, timezone
import json
import logging
from pathlib import Path
import joblib
import numpy as np
import pandas as pd

from app.extensions import db
from app.ml.features import build_features
from app.models import Prediction, PriceHistory, Product

logger = logging.getLogger(__name__)

SAVED_MODELS_DIR = Path(__file__).resolve().parent / "saved_models"
HORIZONS = (7, 15, 30)
MIN_HISTORY_FOR_ML = 31


def _confidence_from_bounds(predicted: float, lower: float, upper: float, is_fallback: bool = False) -> str:
    """Classify confidence level from relative interval width."""
    if is_fallback or predicted <= 0:
        return "Low"
    width_pct = ((upper - lower) / predicted) * 100.0
    if width_pct <= 8.5:
        return "High"
    if width_pct <= 16.5:
        return "Medium"
    return "Low"


def _load_metadata(models_dir: Path) -> dict:
    meta_path = models_dir / "metadata.json"
    if not meta_path.is_file():
        return {}
    try:
        return json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("Could not parse ML metadata.json: %s", exc)
        return {}


def _fallback_forecast_for_product(
    product: Product,
    history_rows: list[PriceHistory],
    latest_date: date,
    current_price: float,
) -> list[dict]:
    """Moving-average fallback forecast when trained ML models or history are unavailable."""
    recent_prices = [float(r.price_inr) for r in history_rows[-14:]] if history_rows else [current_price]
    moving_avg = sum(recent_prices) / len(recent_prices)
    blended = round((0.65 * current_price) + (0.35 * moving_avg), 2)
    blended = max(1.0, blended)

    results = []
    for idx, h in enumerate(HORIZONS, start=1):
        # Gentle spread widening across horizons
        band_pct = 0.08 + (0.02 * idx)
        lower = round(max(1.0, blended * (1.0 - band_pct)), 2)
        upper = round(max(lower + 1.0, blended * (1.0 + band_pct)), 2)
        results.append(
            {
                "product_id": product.id,
                "horizon_days": h,
                "target_date": latest_date + timedelta(days=h),
                "predicted_price_inr": blended,
                "lower_bound_inr": lower,
                "upper_bound_inr": upper,
                "model_name": "Fallback Moving Average",
                "model_version": "fallback",
                "confidence_level": "Low",
                "is_fallback": True,
            }
        )
    return results


def predict_for_product(
    product: Product,
    history_rows: list[PriceHistory],
    models_dir: Path | None = None,
) -> list[dict]:
    """Generate 7, 15, and 30-day INR price forecasts for a single product."""
    if not history_rows:
        return _fallback_forecast_for_product(product, [], date.today(), 1000.0)

    ordered = sorted(history_rows, key=lambda r: r.date)
    latest_row = ordered[-1]
    latest_date = latest_row.date
    current_price = float(latest_row.price_inr)

    m_dir = Path(models_dir) if models_dir else SAVED_MODELS_DIR
    metadata = _load_metadata(m_dir)
    feature_cols = metadata.get("feature_cols")
    residual_quantiles = metadata.get("residual_quantiles", {})
    best_models_meta = metadata.get("best_models", {})
    model_version = metadata.get("model_version", "v1.0")

    if len(ordered) < MIN_HISTORY_FOR_ML or not feature_cols:
        logger.info(
            "Using fallback forecast for product_id=%s (rows=%s, metadata=%s).",
            product.id,
            len(ordered),
            bool(feature_cols),
        )
        return _fallback_forecast_for_product(product, ordered, latest_date, current_price)

    df = pd.DataFrame(
        [
            {
                "product_id": product.id,
                "category": product.category,
                "date": r.date,
                "price_inr": float(r.price_inr),
                "discount_pct": float(r.discount_pct),
                "demand_indicator": float(r.demand_indicator),
            }
            for r in ordered
        ]
    )

    try:
        featured_df, _ = build_features(df)
        latest_features = featured_df.iloc[[-1]][feature_cols]
        if latest_features.isna().any().any():
            raise ValueError("Missing lag features on latest row.")
        X_latest = latest_features.to_numpy(dtype=float)
    except Exception as exc:
        logger.warning("Feature build failed for product_id=%s: %s", product.id, exc)
        return _fallback_forecast_for_product(product, ordered, latest_date, current_price)

    forecasts = []
    for h in HORIZONS:
        h_key = str(h)
        model_info = best_models_meta.get(h_key, {})
        model_file = m_dir / model_info.get("model_file", f"best_model_h{h}.joblib")

        if not model_file.is_file():
            logger.warning("Missing saved model %s; falling back for h=%s.", model_file, h)
            fb_list = _fallback_forecast_for_product(product, ordered, latest_date, current_price)
            forecasts.append(next(item for item in fb_list if item["horizon_days"] == h))
            continue

        try:
            model = joblib.load(model_file)
            pred_pct = float(np.clip(model.predict(X_latest)[0], -0.45, 0.45))
            pred_inr = round(max(1.0, current_price * (1.0 + pred_pct)), 2)

            q = residual_quantiles.get(h_key, {"q10": -0.05, "q90": 0.05})
            q10 = float(q.get("q10", -0.05))
            q90 = float(q.get("q90", 0.05))

            lower = round(max(1.0, pred_inr * (1.0 + q10)), 2)
            upper = round(max(lower + 1.0, pred_inr * (1.0 + q90)), 2)
            conf = _confidence_from_bounds(pred_inr, lower, upper, is_fallback=False)

            forecasts.append(
                {
                    "product_id": product.id,
                    "horizon_days": h,
                    "target_date": latest_date + timedelta(days=h),
                    "predicted_price_inr": pred_inr,
                    "lower_bound_inr": lower,
                    "upper_bound_inr": upper,
                    "model_name": model_info.get("model_name", "ML Model"),
                    "model_version": model_version,
                    "confidence_level": conf,
                    "is_fallback": False,
                }
            )
        except Exception as exc:
            logger.error("Inference error for product_id=%s h=%s: %s", product.id, h, exc)
            fb_list = _fallback_forecast_for_product(product, ordered, latest_date, current_price)
            forecasts.append(next(item for item in fb_list if item["horizon_days"] == h))

    return forecasts


def generate_and_store_predictions(models_dir: Path | None = None) -> dict:
    """Compute 7, 15, and 30-day predictions for all active products and save to SQLite."""
    products = Product.query.filter_by(is_active=True).order_by(Product.id.asc()).all()
    if not products:
        return {"products": 0, "predictions_saved": 0, "fallback_count": 0}

    Prediction.query.delete()
    now_dt = datetime.now(timezone.utc)
    total_saved = 0
    fallback_count = 0

    for product in products:
        history_rows = (
            PriceHistory.query.filter_by(product_id=product.id)
            .order_by(PriceHistory.date.asc())
            .all()
        )
        items = predict_for_product(product, history_rows, models_dir=models_dir)
        for item in items:
            if item["is_fallback"]:
                fallback_count += 1
            db.session.add(
                Prediction(
                    product_id=item["product_id"],
                    generated_at=now_dt,
                    horizon_days=item["horizon_days"],
                    target_date=item["target_date"],
                    predicted_price_inr=item["predicted_price_inr"],
                    lower_bound_inr=item["lower_bound_inr"],
                    upper_bound_inr=item["upper_bound_inr"],
                    model_name=item["model_name"],
                    model_version=item["model_version"],
                )
            )
            total_saved += 1

    db.session.commit()
    return {
        "products": len(products),
        "predictions_saved": total_saved,
        "fallback_count": fallback_count,
    }


def load_test_actual_vs_predicted(product_id: int, horizon_days: int = 15, models_dir: Path | None = None) -> dict | None:
    """Load untouched test-set Actual vs Predicted INR series for one product."""
    m_dir = Path(models_dir) if models_dir else SAVED_MODELS_DIR
    series_path = m_dir / "test_predictions.json"
    if not series_path.is_file():
        return None
    try:
        data = json.loads(series_path.read_text(encoding="utf-8"))
        return data.get(str(horizon_days), {}).get(str(product_id))
    except (OSError, json.JSONDecodeError):
        return None
