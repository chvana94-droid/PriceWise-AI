"""Train and evaluate ML price-forecasting models for 7, 15, and 30-day horizons.

Run with: python scripts/train_models.py
"""

from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from app import create_app
from app.ml.train import train_pipeline


def print_console_summary(metadata: dict):
    """Display a beginner-friendly summary table of test-set model performance."""
    print("\n=== PriceWise AI — ML Model Training & Evaluation Summary ===")
    print(f"Model Version: {metadata['model_version']} | Features: {len(metadata['feature_cols'])}")
    print(f"Optional LSTM Status: {metadata['lstm_status']}")
    print("\nUntouched Test Set Performance (Indian Rupees ₹):")
    print(f"{'Horizon':<8} | {'Model':<18} | {'MAE (₹)':>10} | {'RMSE (₹)':>10} | {'MAPE (%)':>8} | {'Best'}")
    print("-" * 74)
    for row in metadata["metrics_summary"]:
        best_flag = "YES *" if row["is_best"] else ""
        print(
            f"{str(row['horizon_days']) + 'd':<8} | {row['model_name']:<18} | "
            f"{row['mae']:>10,.2f} | {row['rmse']:>10,.2f} | {row['mape']:>7.2f}% | {best_flag}"
        )
    if not metadata["lstm_available"]:
        print("All horizons | LSTM               |        N/A |        N/A |      N/A | Not available")
    print("\nSaved trained models & metadata to app/ml/saved_models/ and ModelPerformance table.")


def main():
    app = create_app()
    with app.app_context():
        metadata = train_pipeline(persist_to_db=True, save_processed=True)
        print_console_summary(metadata)


if __name__ == "__main__":
    main()
