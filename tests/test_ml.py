"""Stage 4 ML pipeline tests: no-leakage check, chronological splits, metrics, and training."""

from datetime import date
import numpy as np
import pandas as pd

from app.extensions import db
from app.ml.evaluate import compute_regression_metrics, compute_residual_quantiles
from app.ml.features import build_features
from app.ml.lstm_model import is_lstm_available
from app.ml.train import chronological_split_masks, train_pipeline
from app.models import ModelPerformance
from data.generate_dataset import generate_rows


def test_features_have_no_future_leakage():
    """Mutating future prices (t > cutoff) must NOT change any feature at t <= cutoff."""
    rows = [r for r in generate_rows(end_date=date(2026, 12, 8), days=120, seed=42) if r["product_id"] in (1, 2)]
    df_orig = pd.DataFrame(rows)
    df_mutated = df_orig.copy()

    cutoff = "2026-11-10"
    # Extreme mutation on all rows strictly after cutoff
    df_mutated.loc[df_mutated["date"] > cutoff, "price_inr"] *= 10.0
    df_mutated.loc[df_mutated["date"] > cutoff, "discount_pct"] = 95.0
    df_mutated.loc[df_mutated["date"] > cutoff, "demand_indicator"] = 0.99

    feat_orig, feature_cols = build_features(df_orig)
    feat_mut, _ = build_features(df_mutated)

    past_mask = feat_orig["date"] <= pd.to_datetime(cutoff)
    a = feat_orig.loc[past_mask, feature_cols].fillna(-999.0).to_numpy(dtype=float)
    b = feat_mut.loc[past_mask, feature_cols].fillna(-999.0).to_numpy(dtype=float)
    assert np.allclose(a, b), "Future price mutations leaked into past feature values!"


def test_chronological_split_respects_order_and_horizon_gap():
    """Splits must be strictly ordered in time per product with an h-day gap."""
    rows = [r for r in generate_rows(end_date=date(2026, 12, 8), days=200, seed=42) if r["product_id"] == 1]
    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date"])

    horizon = 15
    tr_mask, va_mask, te_mask = chronological_split_masks(df, horizon_days=horizon)
    assert tr_mask.any() and va_mask.any() and te_mask.any()
    assert not (tr_mask & va_mask).any()
    assert not (va_mask & te_mask).any()

    tr_max_idx = np.where(tr_mask)[0].max()
    va_min_idx = np.where(va_mask)[0].min()
    va_max_idx = np.where(va_mask)[0].max()
    te_min_idx = np.where(te_mask)[0].min()

    assert va_min_idx - tr_max_idx > horizon
    assert te_min_idx - va_max_idx > horizon


def test_regression_metrics_correctness():
    """Verify hand-calculated MAE, RMSE, MAPE, and residual quantiles."""
    y_true = [100.0, 200.0]
    y_pred = [110.0, 180.0]
    metrics = compute_regression_metrics(y_true, y_pred)
    # abs errors: 10 and 20 -> MAE = 15.0; squared: (100+400)/2 = 250 -> RMSE = 15.81
    # pct errors: 10% and 10% -> MAPE = 10.0%
    assert metrics["mae"] == 15.0
    assert metrics["rmse"] == 15.81
    assert metrics["mape"] == 10.0

    quantiles = compute_residual_quantiles(y_true, y_pred)
    assert quantiles["q10"] < 0 < quantiles["q90"]


def test_training_pipeline_runs_on_small_dataset(tmp_path):
    """Run full ML training pipeline on a compact dataset and verify saved artifacts."""
    rows = [r for r in generate_rows(end_date=date(2026, 12, 8), days=160, seed=42) if r["product_id"] in (1, 3)]
    df_small = pd.DataFrame(rows)

    meta = train_pipeline(
        df=df_small,
        save_dir=tmp_path,
        save_processed=False,
        persist_to_db=False,
        fast_mode=True,
    )

    assert meta["horizons"] == [7, 15, 30]
    for h in (7, 15, 30):
        assert (tmp_path / f"best_model_h{h}.joblib").is_file()
        assert str(h) in meta["best_models"]
        assert str(h) in meta["residual_quantiles"]
    assert (tmp_path / "metadata.json").is_file()
    assert (tmp_path / "test_predictions.json").is_file()

    if not is_lstm_available():
        assert "Not available" in meta["lstm_status"]

    for row in meta["metrics_summary"]:
        assert row["mae"] >= 0
        assert row["rmse"] >= 0
        assert row["mape"] >= 0


def test_model_performance_api_and_dashboard_view(app, client):
    """Verify /api/model-performance and /dashboard render ModelPerformance data."""
    with app.app_context():
        db.session.add(
            ModelPerformance(
                model_name="XGBoost",
                horizon_days=15,
                mae=850.5,
                rmse=1120.25,
                mape=2.45,
                train_rows=8000,
                val_rows=1700,
                test_rows=1700,
                is_best=True,
                model_version="v1.0",
            )
        )
        db.session.commit()

    api_resp = client.get("/api/model-performance")
    assert api_resp.status_code == 200
    payload = api_resp.get_json()
    assert payload["currency"] == "INR"
    assert len(payload["metrics"]) == 1
    assert payload["metrics"][0]["model_name"] == "XGBoost"

    dash_resp = client.get("/dashboard")
    assert dash_resp.status_code == 200
    html = dash_resp.get_data(as_text=True)
    assert "ML Model Evaluation" in html
    assert "XGBoost" in html
    assert "₹851" in html or "₹850" in html
