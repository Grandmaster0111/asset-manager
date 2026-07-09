"""
conftest.py — Shared pytest fixtures for the Asset Manager test suite.

This module creates a temporary, in-memory SQLite application for every
test so that no real database is ever touched.
"""
import pytest
from werkzeug.security import generate_password_hash

from app import create_app, db as _db
from app.models import User, Category, Asset, Transaction


# ---------------------------------------------------------------------------
# Test Configuration
# ---------------------------------------------------------------------------

class TestConfig:
    """Override prod config to use isolated in-memory databases for testing."""
    TESTING = True
    WTF_CSRF_ENABLED = False          # disable CSRF so POST tests are simple
    SECRET_KEY = "test-secret-key"

    # Both the main DB and the users DB use in-memory SQLite
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_BINDS = {"users": "sqlite:///:memory:"}
    SQLALCHEMY_TRACK_MODIFICATIONS = False


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def app():
    """Create a Flask application instance configured for the whole test session."""
    application = create_app(TestConfig)
    with application.app_context():
        _db.create_all()          # create all tables in both binds
        _seed_db()                # insert baseline data once
        yield application
        _db.drop_all()


@pytest.fixture()
def client(app):
    """Return a Flask test client that shares the session-scoped app."""
    return app.test_client()


@pytest.fixture()
def admin_client(client):
    """Return a test client that is already logged in as the admin user."""
    client.post(
        "/login",
        data={"username": "admin", "password": "admin123"},
        follow_redirects=True,
    )
    return client


@pytest.fixture()
def regular_client(client):
    """Return a test client that is already logged in as a regular user."""
    client.post(
        "/login",
        data={"username": "testuser", "password": "user123"},
        follow_redirects=True,
    )
    return client


# ---------------------------------------------------------------------------
# Seed helper
# ---------------------------------------------------------------------------

def _seed_db():
    """Insert baseline users, categories, and assets needed by tests."""
    # --- Users ---
    admin = User(
        username="admin",
        password_hash=generate_password_hash("admin123"),
        is_admin=True,
    )
    regular = User(
        username="testuser",
        password_hash=generate_password_hash("user123"),
        is_admin=False,
    )
    _db.session.add_all([admin, regular])

    # --- Categories ---
    cat_electronics = Category(name="Electronics")
    cat_furniture   = Category(name="Furniture")
    _db.session.add_all([cat_electronics, cat_furniture])
    _db.session.commit()

    # --- Assets ---
    laptop = Asset(
        unique_id="EL-001",
        name="Laptop",
        owner="IT Dept",
        category=cat_electronics,
        status="Available",
    )
    chair = Asset(
        unique_id="FU-001",
        name="Office Chair",
        owner="Admin Dept",
        category=cat_furniture,
        status="Borrowed",
    )
    _db.session.add_all([laptop, chair])
    _db.session.commit()
