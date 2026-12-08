"""Initialize the SQLite database and create all 8 PriceWise AI tables.

Run with: python scripts/init_db.py
"""

from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from app import create_app
from app.extensions import db


def init_database(app=None):
    """Create all database tables defined in app.models."""
    target_app = app or create_app()
    with target_app.app_context():
        db.create_all()
        table_names = sorted(db.metadata.tables.keys())
    return table_names


if __name__ == "__main__":
    tables = init_database()
    print(f"Database initialized successfully with {len(tables)} tables:")
    for name in tables:
        print(f"  - {name}")
