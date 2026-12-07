"""Shared pytest fixtures for PriceWise AI."""

import pytest

from app import create_app


@pytest.fixture()
def app():
    """Create a Flask app configured with an in-memory test setup."""
    application = create_app("testing")
    yield application


@pytest.fixture()
def client(app):
    """Return a Flask test client for making HTTP requests without a live server."""
    return app.test_client()
