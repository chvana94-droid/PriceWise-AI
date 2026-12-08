"""ML training, chronological validation, model selection, and artifact saving.

Beginner ML Concepts Explained:
1. Train / Validation / Test Split:
   - Train set (~70% oldest data): models learn price patterns here.
   - Validation set (~15% middle data): used to tune settings and pick the best model.
   - Test set (~15% newest data): kept completely untouched until final scoring to show
     how well the chosen model works on unseen future-like dates.
2. Why never shuffle?
   Prices depend on time order. Shuffling lets future dates leak into training.
   We also leave an h-day gap between splits so target price(t + h) never crosses boundaries.
3. Why predict relative % change and convert back to ₹?
   Products range from ₹500 to ₹90,000+. Predicting % change puts every product
   on a fair scale, then `predicted_inr = current_price * (1 + predicted_pct)`.
"""

from datetime import datetime, timezone
import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor

from app.ml.evaluate import compute_regression_metrics, compute_residual_quantiles
from app.ml.features import add_horizon_target, build_features
from app.ml.lstm_model import is_lstm_available, train_and_evaluate_lstm


BASE_DIR = Path(__file__).resolve().parent.parent.parent
SAVED_MODELS_DIR = Path(__file__).resolve().parent / "saved_models"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
HORIZONS = (7, 15, 30)
MODEL_VERSION = "v1.0"


def load_training_dataframe_from_db() -> pd.DataFrame:
    """Query PriceHistory joined with Product metadata into a pandas DataFrame."""
    from app.extensions import db
    from app.models import PriceHistory, Product

    rows = (
        db.session.query(
            PriceHistory.product_id,
            Product.name.label("product_name"),
            Product.brand,
            Product.category,
            PriceHistory.date,
            PriceHistory.price_inr,
            PriceHistory.discount_pct,
            PriceHistory.seller,
            PriceHistory.demand_indicator,
            PriceHistory.data_source,
        )
        .join(Product, PriceHistory.product_id == Product.id)
        .filter(Product.is_active.is_(True))
        .order_by(PriceHistory.product_id.asc(), PriceHistory.date.asc())
        .all()
    )
    return pd.DataFrame(
        [
            {
                "product_id": r.product_id,
                "product_name": r.product_name,
                "brand": r.brand,
                "category": r.category,
                "date": r.date,
                "price_inr": float(r.price_inr),
                "discount_pct": float(r.discount_pct),
                "seller": r.seller,
                "demand_indicator": float(r.demand_indicator),
                "data_source": r.data_source,
            }
            for r in rows
        ]
    )


def chronological_split_masks(df: pd.DataFrame, horizon_days: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Create strict per-product chronological train/val/test masks with h-day horizon gaps.

    Reserves two gaps of `horizon_days` rows between Train->Val and Val->Test first,
    then divides the remaining usable rows 70% / 15% / 15% in strict time order.
    """
    n = len(df)
    train_mask = np.zeros(n, dtype=bool)
    val_mask = np.zeros(n, dtype=bool)
    test_mask = np.zeros(n, dtype=bool)

    for _, grp in df.groupby("product_id", sort=False):
        idxs = grp.index.to_numpy()
        m = len(idxs)
        gap = horizon_days if m >= (2 * horizon_days + 10) else max(1, m // 12)
        usable = max(3, m - 2 * gap)

        n_tr = max(1, int(usable * 0.70))
        n_va = max(1, int(usable * 0.15))
        if n_tr + n_va >= usable:
            n_tr = max(1, usable - 2)
            n_va = 1

        tr_end = n_tr
        va_start = tr_end + gap
        va_end = va_start + n_va
        te_start = va_end + gap

        train_mask[idxs[:tr_end]] = True
        if va_start < va_end <= m:
            val_mask[idxs[va_start:va_end]] = True
        if te_start < m:
            test_mask[idxs[te_start:]] = True

    return train_mask, val_mask, test_mask


def _pct_to_inr(current_prices: np.ndarray, pred_pct: np.ndarray) -> np.ndarray:
    """Convert predicted percentage change back to strictly positive INR prices."""
    clipped_pct = np.clip(pred_pct, -0.45, 0.45)
    return np.maximum(1.0, current_prices * (1.0 + clipped_pct))


def _fit_linear_regression(X_tr, y_tr):
    """Fit a standardized Linear Regression baseline model."""
    pipe = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("regressor", LinearRegression()),
        ]
    )
    pipe.fit(X_tr, y_tr)
    return pipe, {"scaler": "StandardScaler"}


def _fit_best_random_forest(X_tr, y_tr, X_val, p_val, y_val_inr, fast_mode=False):
    """Select Random Forest hyperparameters using validation RMSE."""
    grid = (
        [{"n_estimators": 40, "max_depth": 8}]
        if fast_mode
        else [
            {"n_estimators": 80, "max_depth": 8},
            {"n_estimators": 140, "max_depth": 12},
        ]
    )
    best_model, best_params, best_rmse = None, None, float("inf")
    for params in grid:
        rf = RandomForestRegressor(
            n_estimators=params["n_estimators"],
            max_depth=params["max_depth"],
            min_samples_leaf=5,
            random_state=42,
            n_jobs=-1,
        )
        rf.fit(X_tr, y_tr)
        val_pred_inr = _pct_to_inr(p_val, rf.predict(X_val))
        rmse = compute_regression_metrics(y_val_inr, val_pred_inr)["rmse"]
        if rmse < best_rmse:
            best_rmse = rmse
            best_model = rf
            best_params = params
    return best_model, best_params


def _fit_best_xgboost(X_tr, y_tr, X_val, p_val, y_val_inr, fast_mode=False):
    """Select XGBoost hyperparameters using validation RMSE."""
    grid = (
        [{"n_estimators": 40, "max_depth": 4, "learning_rate": 0.08}]
        if fast_mode
        else [
            {"n_estimators": 100, "max_depth": 4, "learning_rate": 0.05},
            {"n_estimators": 160, "max_depth": 5, "learning_rate": 0.07},
        ]
    )
    best_model, best_params, best_rmse = None, None, float("inf")
    for params in grid:
        xgb = XGBRegressor(
            n_estimators=params["n_estimators"],
            max_depth=params["max_depth"],
            learning_rate=params["learning_rate"],
            subsample=0.85,
            colsample_bytree=0.85,
            objective="reg:squarederror",
            random_state=42,
            n_jobs=4,
        )
        xgb.fit(X_tr, y_tr)
        val_pred_inr = _pct_to_inr(p_val, xgb.predict(X_val))
        rmse = compute_regression_metrics(y_val_inr, val_pred_inr)["rmse"]
        if rmse < best_rmse:
            best_rmse = rmse
            best_model = xgb
            best_params = params
    return best_model, best_params


def _extract_feature_importances(model, feature_cols: list[str], top_k: int = 12) -> list[dict]:
    """Return top_k feature importances for tree models (or normalized coefs for linear)."""
    raw_imp = None
    if hasattr(model, "feature_importances_"):
        raw_imp = np.asarray(model.feature_importances_, dtype=float)
    elif hasattr(model, "named_steps") and "regressor" in model.named_steps:
        raw_imp = np.abs(np.asarray(model.named_steps["regressor"].coef_, dtype=float))

    if raw_imp is None or raw_imp.size != len(feature_cols):
        return []

    total = float(np.sum(raw_imp)) or 1.0
    pairs = sorted(
        zip(feature_cols, raw_imp / total),
        key=lambda item: item[1],
        reverse=True,
    )[:top_k]
    return [{"feature": name, "importance": round(float(score) * 100.0, 2)} for name, score in pairs]


def train_pipeline(
    df: pd.DataFrame | None = None,
    save_dir: Path | None = None,
    save_processed: bool = True,
    persist_to_db: bool = True,
    fast_mode: bool = False,
) -> dict:
    """Run feature engineering, chronological training, comparison, and artifact persistence."""
    raw_df = df.copy() if df is not None else load_training_dataframe_from_db()
    if raw_df.empty:
        raise ValueError("Cannot train ML models on an empty dataset.")

    models_dir = Path(save_dir) if save_dir else SAVED_MODELS_DIR
    models_dir.mkdir(parents=True, exist_ok=True)

    featured_df, feature_cols = build_features(raw_df)
    if save_processed:
        PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
        featured_df.to_csv(PROCESSED_DIR / "engineered_features.csv", index=False)

    trained_at = datetime.now(timezone.utc).isoformat()
    all_performances = []
    best_models_meta = {}
    residual_quantiles = {}
    feature_importances = {}
    test_series_by_horizon = {}

    for horizon in HORIZONS:
        hdf = add_horizon_target(featured_df, horizon)
        # Drop warm-up lag rows (missing lag_30) and trailing rows without future target
        valid_df = hdf.dropna(subset=feature_cols + ["target_price_inr", "target_pct"]).reset_index(drop=True)
        train_mask, val_mask, test_mask = chronological_split_masks(valid_df, horizon)

        X_tr = valid_df.loc[train_mask, feature_cols].to_numpy(dtype=float)
        y_tr = valid_df.loc[train_mask, "target_pct"].to_numpy(dtype=float)

        X_val = valid_df.loc[val_mask, feature_cols].to_numpy(dtype=float)
        p_val = valid_df.loc[val_mask, "price_inr"].to_numpy(dtype=float)
        y_val_inr = valid_df.loc[val_mask, "target_price_inr"].to_numpy(dtype=float)

        X_te = valid_df.loc[test_mask, feature_cols].to_numpy(dtype=float)
        p_te = valid_df.loc[test_mask, "price_inr"].to_numpy(dtype=float)
        y_te_inr = valid_df.loc[test_mask, "target_price_inr"].to_numpy(dtype=float)

        n_train = int(train_mask.sum())
        n_val = int(val_mask.sum())
        n_test = int(test_mask.sum())

        # 1. Naive baseline (forecast = current price)
        naive_test_metrics = compute_regression_metrics(y_te_inr, p_te)
        all_performances.append(
            {
                "model_name": "Naive Baseline",
                "horizon_days": horizon,
                "mae": naive_test_metrics["mae"],
                "rmse": naive_test_metrics["rmse"],
                "mape": naive_test_metrics["mape"],
                "train_rows": n_train,
                "val_rows": n_val,
                "test_rows": n_test,
                "is_best": False,
                "status": "Evaluated",
            }
        )

        # 2. Linear Regression, Random Forest, XGBoost
        lr_model, lr_params = _fit_linear_regression(X_tr, y_tr)
        rf_model, rf_params = _fit_best_random_forest(X_tr, y_tr, X_val, p_val, y_val_inr, fast_mode=fast_mode)
        xgb_model, xgb_params = _fit_best_xgboost(X_tr, y_tr, X_val, p_val, y_val_inr, fast_mode=fast_mode)

        candidates = [
            ("Linear Regression", lr_model, lr_params),
            ("Random Forest", rf_model, rf_params),
            ("XGBoost", xgb_model, xgb_params),
        ]

        horizon_candidates = []
        for name, model_obj, params in candidates:
            val_pred_inr = _pct_to_inr(p_val, model_obj.predict(X_val))
            test_pred_inr = _pct_to_inr(p_te, model_obj.predict(X_te))
            val_metrics = compute_regression_metrics(y_val_inr, val_pred_inr)
            test_metrics = compute_regression_metrics(y_te_inr, test_pred_inr)
            horizon_candidates.append(
                {
                    "model_name": name,
                    "model_obj": model_obj,
                    "params": params,
                    "val_metrics": val_metrics,
                    "test_metrics": test_metrics,
                    "val_pred_inr": val_pred_inr,
                    "test_pred_inr": test_pred_inr,
                }
            )

        # Optional LSTM evaluation (gracefully skipped when TensorFlow is absent)
        lstm_res = train_and_evaluate_lstm(
            valid_df,
            feature_cols,
            horizon,
            train_mask,
            val_mask,
            test_mask,
            save_path=models_dir / f"lstm_h{horizon}.keras",
        )

        # Pick best ML model by lowest validation RMSE
        winner = min(horizon_candidates, key=lambda c: c["val_metrics"]["rmse"])

        for cand in horizon_candidates:
            is_winner = cand["model_name"] == winner["model_name"]
            all_performances.append(
                {
                    "model_name": cand["model_name"],
                    "horizon_days": horizon,
                    "mae": cand["test_metrics"]["mae"],
                    "rmse": cand["test_metrics"]["rmse"],
                    "mape": cand["test_metrics"]["mape"],
                    "train_rows": n_train,
                    "val_rows": n_val,
                    "test_rows": n_test,
                    "is_best": is_winner,
                    "status": "Trained",
                }
            )

        # Save winning model artifact with joblib so app never retrains at startup
        model_file = models_dir / f"best_model_h{horizon}.joblib"
        joblib.dump(winner["model_obj"], model_file)

        # Save validation residual quantiles for Stage 5 uncertainty intervals
        residual_quantiles[str(horizon)] = compute_residual_quantiles(y_val_inr, winner["val_pred_inr"])

        # Prefer tree feature importance from XGBoost/RF if winner is linear, or winner directly
        imp_model = winner["model_obj"]
        if winner["model_name"] == "Linear Regression":
            imp_model = xgb_model
        feature_importances[str(horizon)] = _extract_feature_importances(imp_model, feature_cols, top_k=12)

        best_models_meta[str(horizon)] = {
            "model_name": winner["model_name"],
            "model_file": model_file.name,
            "params": winner["params"],
            "val_metrics": winner["val_metrics"],
            "test_metrics": winner["test_metrics"],
        }

        # Store test-set actual vs predicted series per product for evaluation charts
        test_df = valid_df.loc[test_mask, ["product_id", "date"]].copy()
        test_df["actual_inr"] = np.round(y_te_inr, 2)
        test_df["predicted_inr"] = np.round(winner["test_pred_inr"], 2)
        per_product_series = {}
        for pid, grp in test_df.groupby("product_id"):
            per_product_series[str(int(pid))] = {
                "dates": pd.to_datetime(grp["date"]).dt.strftime("%Y-%m-%d").tolist(),
                "actual_inr": grp["actual_inr"].tolist(),
                "predicted_inr": grp["predicted_inr"].tolist(),
            }
        test_series_by_horizon[str(horizon)] = per_product_series

        if not lstm_res["available"]:
            # Record LSTM status clearly in metadata (not inserted as fake numeric score)
            pass

    metadata = {
        "model_version": MODEL_VERSION,
        "trained_at": trained_at,
        "horizons": list(HORIZONS),
        "feature_cols": feature_cols,
        "best_models": best_models_meta,
        "residual_quantiles": residual_quantiles,
        "feature_importances": feature_importances,
        "lstm_available": is_lstm_available(),
        "lstm_status": "Trained" if is_lstm_available() else "Not available (TensorFlow not installed)",
        "metrics_summary": all_performances,
    }
    (models_dir / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    (models_dir / "test_predictions.json").write_text(
        json.dumps(test_series_by_horizon), encoding="utf-8"
    )

    if persist_to_db:
        from app.extensions import db
        from app.models import ModelPerformance

        db.session.query(ModelPerformance).delete()
        now_dt = datetime.now(timezone.utc)
        for row in all_performances:
            db.session.add(
                ModelPerformance(
                    model_name=row["model_name"],
                    horizon_days=row["horizon_days"],
                    mae=row["mae"],
                    rmse=row["rmse"],
                    mape=row["mape"],
                    train_rows=row["train_rows"],
                    val_rows=row["val_rows"],
                    test_rows=row["test_rows"],
                    is_best=row["is_best"],
                    trained_at=now_dt,
                    model_version=MODEL_VERSION,
                )
            )
        db.session.commit()

    return metadata
