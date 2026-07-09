"""
test_models.py — Unit tests for SQLAlchemy database models.

These tests verify that models can be created with correct defaults and
that relationships resolve properly. No HTTP layer is involved.
"""
import pytest
from datetime import datetime, timedelta

from app import db
from app.models import User, Category, Asset, Transaction


class TestUserModel:
    """Tests for the User model."""

    def test_user_exists_after_seed(self, app):
        """The seed should create admin and testuser accounts."""
        with app.app_context():
            admin = User.query.filter_by(username="admin").first()
            assert admin is not None
            assert admin.is_admin is True

            regular = User.query.filter_by(username="testuser").first()
            assert regular is not None
            assert regular.is_admin is False

    def test_user_username_is_unique(self, app):
        """Inserting a duplicate username should raise an IntegrityError."""
        from sqlalchemy.exc import IntegrityError
        with app.app_context():
            dup = User(username="admin", password_hash="irrelevant")
            db.session.add(dup)
            with pytest.raises(IntegrityError):
                db.session.commit()
            db.session.rollback()


class TestCategoryModel:
    """Tests for the Category model."""

    def test_categories_seeded(self, app):
        """Electronics and Furniture categories should exist after seeding."""
        with app.app_context():
            names = [c.name for c in Category.query.all()]
            assert "Electronics" in names
            assert "Furniture" in names

    def test_category_name_is_unique(self, app):
        """Inserting a duplicate category name should raise an IntegrityError."""
        from sqlalchemy.exc import IntegrityError
        with app.app_context():
            dup = Category(name="Electronics")
            db.session.add(dup)
            with pytest.raises(IntegrityError):
                db.session.commit()
            db.session.rollback()


class TestAssetModel:
    """Tests for the Asset model."""

    def test_default_status_is_available(self, app):
        """A newly created Asset should default to 'Available' status."""
        with app.app_context():
            cat = Category.query.filter_by(name="Electronics").first()
            asset = Asset(
                unique_id="TEST-001",
                name="Test Monitor",
                owner="QA Dept",
                category=cat,
            )
            db.session.add(asset)
            db.session.commit()
            assert asset.status == "Available"
            # Cleanup
            db.session.delete(asset)
            db.session.commit()

    def test_asset_category_relationship(self, app):
        """Asset.category should resolve to the correct Category object."""
        with app.app_context():
            laptop = Asset.query.filter_by(unique_id="EL-001").first()
            assert laptop is not None
            assert laptop.category.name == "Electronics"

    def test_asset_unique_id_is_unique(self, app):
        """Duplicate unique_id should raise an IntegrityError."""
        from sqlalchemy.exc import IntegrityError
        with app.app_context():
            cat = Category.query.filter_by(name="Furniture").first()
            dup = Asset(unique_id="EL-001", name="Dup", owner="Dup Dept", category=cat)
            db.session.add(dup)
            with pytest.raises(IntegrityError):
                db.session.commit()
            db.session.rollback()


class TestTransactionModel:
    """Tests for the Transaction model."""

    def test_create_transaction(self, app):
        """A Transaction should link correctly to its Asset."""
        with app.app_context():
            asset = Asset.query.filter_by(unique_id="EL-001").first()
            tx = Transaction(
                asset_id=asset.id,
                borrower_name="John Doe",
                borrower_email="john@example.com",
                witness_name="Jane Smith",
                witness_email="jane@example.com",
                due_date=datetime.now() + timedelta(days=7),
            )
            db.session.add(tx)
            db.session.commit()

            assert tx.id is not None
            assert tx.asset.name == "Laptop"
            assert tx.return_date is None   # not returned yet

            # Cleanup
            db.session.delete(tx)
            db.session.commit()

    def test_transaction_default_witness(self, app):
        """Transaction should default witness info when omitted."""
        with app.app_context():
            asset = Asset.query.filter_by(unique_id="EL-001").first()
            tx = Transaction(
                asset_id=asset.id,
                borrower_name="Alice",
                borrower_email="alice@example.com",
                due_date=datetime.now() + timedelta(days=3),
            )
            db.session.add(tx)
            db.session.commit()

            assert tx.witness_name == "Unknown Witness"
            assert tx.witness_email == "unknown@example.com"

            # Cleanup
            db.session.delete(tx)
            db.session.commit()
