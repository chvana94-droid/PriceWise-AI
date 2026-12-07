"""Shared Flask extensions initialized in app/__init__.py.

Keeping extensions here avoids circular import errors between models and routes.
"""

from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()

# Background job scheduler (APScheduler) will be initialized here in Stage 8.
scheduler = None
