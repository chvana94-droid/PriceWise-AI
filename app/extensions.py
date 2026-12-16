"""Shared Flask extensions initialized in app/__init__.py.

Keeping extensions here avoids circular import errors between models and routes.
"""

from apscheduler.schedulers.background import BackgroundScheduler
from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()

# Background job scheduler (APScheduler) initialized safely in app/__init__.py.
scheduler: BackgroundScheduler | None = None
