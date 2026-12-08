"""Optional LSTM time-series model with graceful fallback when TensorFlow is absent.

TensorFlow often lacks wheel support for the newest Python releases or may be
skipped in lightweight setups. If TensorFlow cannot be imported, this module logs
a clear message and returns `available=False` so the rest of PriceWise AI runs normally.
"""

import logging
import numpy as np

logger = logging.getLogger(__name__)

SEQUENCE_WINDOW = 30

try:
    import tensorflow as tf  # type: ignore
    from tensorflow import keras  # type: ignore

    TENSORFLOW_AVAILABLE = True
except ImportError:
    tf = None
    keras = None
    TENSORFLOW_AVAILABLE = False


def is_lstm_available() -> bool:
    """Return True if TensorFlow/Keras is installed and usable."""
    return TENSORFLOW_AVAILABLE


def train_and_evaluate_lstm(
    df_featured,
    feature_cols: list[str],
    horizon_days: int,
    train_mask: np.ndarray,
    val_mask: np.ndarray,
    test_mask: np.ndarray,
    save_path=None,
) -> dict:
    """Train a 30-day sequence LSTM if TensorFlow is installed; otherwise skip gracefully."""
    if not TENSORFLOW_AVAILABLE:
        msg = (
            f"TensorFlow is not installed; skipping optional LSTM for {horizon_days}-day "
            "horizon (marked 'Not available')."
        )
        logger.info(msg)
        return {
            "available": False,
            "model_name": "LSTM",
            "status": "Not available",
            "message": msg,
        }

    # Build per-product 30-day sequences strictly respecting chronological boundaries.
    from sklearn.preprocessing import StandardScaler
    from app.ml.evaluate import compute_regression_metrics

    scaler = StandardScaler()
    train_X_raw = df_featured.loc[train_mask, feature_cols].to_numpy(dtype=float)
    scaler.fit(train_X_raw)

    def build_sequences(mask):
        seqs, targets, current_prices = [], [], []
        work = df_featured.copy()
        work["_mask"] = mask
        for _, grp in work.groupby("product_id"):
            grp = grp.sort_values("date").reset_index(drop=True)
            scaled = scaler.transform(grp[feature_cols].to_numpy(dtype=float))
            for idx in range(SEQUENCE_WINDOW - 1, len(grp)):
                if not grp.loc[idx, "_mask"]:
                    continue
                seqs.append(scaled[idx - SEQUENCE_WINDOW + 1 : idx + 1])
                targets.append(float(grp.loc[idx, "target_pct"]))
                current_prices.append(float(grp.loc[idx, "price_inr"]))
        return np.array(seqs), np.array(targets), np.array(current_prices)

    X_tr, y_tr, _ = build_sequences(train_mask)
    X_val, y_val, p_val = build_sequences(val_mask)
    X_te, y_te, p_te = build_sequences(test_mask)

    if len(X_tr) < 32 or len(X_val) == 0 or len(X_te) == 0:
        return {
            "available": False,
            "model_name": "LSTM",
            "status": "Not available",
            "message": "Insufficient sequence rows for LSTM training.",
        }

    model = keras.Sequential(
        [
            keras.layers.Input(shape=(SEQUENCE_WINDOW, len(feature_cols))),
            keras.layers.LSTM(32, return_sequences=False),
            keras.layers.Dropout(0.15),
            keras.layers.Dense(16, activation="relu"),
            keras.layers.Dense(1),
        ]
    )
    model.compile(optimizer="adam", loss="mse")
    early_stop = keras.callbacks.EarlyStopping(monitor="val_loss", patience=2, restore_best_weights=True)
    model.fit(
        X_tr,
        y_tr,
        validation_data=(X_val, y_val),
        epochs=8,
        batch_size=64,
        verbose=0,
        callbacks=[early_stop],
    )

    val_pred_inr = np.maximum(1.0, p_val * (1.0 + np.clip(model.predict(X_val, verbose=0).ravel(), -0.5, 0.5)))
    test_pred_inr = np.maximum(1.0, p_te * (1.0 + np.clip(model.predict(X_te, verbose=0).ravel(), -0.5, 0.5)))
    val_true_inr = p_val * (1.0 + y_val)
    test_true_inr = p_te * (1.0 + y_te)

    if save_path is not None:
        model.save(save_path)

    return {
        "available": True,
        "model_name": "LSTM",
        "status": "Trained",
        "val_metrics": compute_regression_metrics(val_true_inr, val_pred_inr),
        "test_metrics": compute_regression_metrics(test_true_inr, test_pred_inr),
    }
