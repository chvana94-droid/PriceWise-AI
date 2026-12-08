"""Generate 7, 15, and 30-day ML price predictions and save them to SQLite.

Run with: python scripts/run_predictions.py
"""

from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from app import create_app
from app.ml.predict import generate_and_store_predictions


def main():
    app = create_app()
    with app.app_context():
        summary = generate_and_store_predictions()
        print(
            f"Generated {summary['predictions_saved']} predictions across "
            f"{summary['products']} products (fallbacks: {summary['fallback_count']})."
        )


if __name__ == "__main__":
    main()
