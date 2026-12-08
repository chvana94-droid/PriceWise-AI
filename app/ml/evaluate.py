"""Model evaluation metrics and helpers for PriceWise AI.

Beginner ML Concept — How do we measure forecast accuracy?
- MAE (Mean Absolute Error, in ₹): Average rupee difference between predicted and actual prices.
  Easy to interpret: "On average, our forecast is off by ₹X."
- RMSE (Root Mean Squared Error, in ₹): Similar to MAE, but penalizes large mistakes more heavily.
- MAPE (Mean Absolute Percentage Error, in %): Average percentage error relative to actual price,
  making it fair to compare a ₹600 serum with a ₹90,000 laptop.
"""

import numpy as np


def compute_regression_metrics(y_true_inr, y_pred_inr) -> dict:
    """Compute MAE (₹), RMSE (₹), and safe MAPE (%) on positive INR prices."""
    y_true = np.asarray(y_true_inr, dtype=float)
    y_pred = np.asarray(y_pred_inr, dtype=float)

    if y_true.size == 0:
        return {"mae": 0.0, "rmse": 0.0, "mape": 0.0}

    errors = y_pred - y_true
    abs_errors = np.abs(errors)
    mae = float(np.mean(abs_errors))
    rmse = float(np.sqrt(np.mean(errors ** 2)))

    # Guard against division by zero if any unexpected 0 appears
    safe_denom = np.maximum(np.abs(y_true), 1e-6)
    mape = float(np.mean(abs_errors / safe_denom) * 100.0)

    return {
        "mae": round(mae, 2),
        "rmse": round(rmse, 2),
        "mape": round(mape, 2),
    }


def compute_residual_quantiles(y_true_inr, y_pred_inr) -> dict:
    """Compute 10th and 90th percentile relative residuals for uncertainty bands."""
    y_true = np.asarray(y_true_inr, dtype=float)
    y_pred = np.asarray(y_pred_inr, dtype=float)
    if y_true.size == 0:
        return {"q10": -0.05, "q90": 0.05}

    safe_pred = np.maximum(y_pred, 1e-6)
    rel_residuals = (y_true - y_pred) / safe_pred
    q10 = float(np.percentile(rel_residuals, 10))
    q90 = float(np.percentile(rel_residuals, 90))

    # Ensure sensible asymmetric/symmetric bounds around 0
    return {
        "q10": round(min(q10, -0.015), 4),
        "q90": round(max(q90, 0.015), 4),
    }
