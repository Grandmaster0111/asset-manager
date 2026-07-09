"""
test_transactions.py — Integration tests for borrow / transfer / history routes.

Covers the asset borrowing workflow:
  - Transferring (borrowing) an asset creates a Transaction record.
  - The asset status becomes 'Borrowed' after a transfer.
  - The /history page lists past transactions.
  - The history limit of 3 transactions per asset is enforced.
"""
from datetime import datetime, timedelta

from app import db
from app.models import Asset, Transaction, Category


def _get_available_laptop_id(app):
    """Helper: return the id of the seeded Laptop asset."""
    with app.app_context():
        laptop = Asset.query.filter_by(unique_id="EL-001").first()
        # Reset to Available for a clean test run
        laptop.status = "Available"
        db.session.commit()
        return laptop.id


class TestTransferAsset:
    """Tests for the POST /transfer/<id> route (borrow workflow)."""

    def test_admin_can_borrow_asset(self, admin_client, app):
        """Admin should be able to borrow an Available asset."""
        asset_id = _get_available_laptop_id(app)

        response = admin_client.post(
            f"/transfer/{asset_id}",
            data={"witness_name": "Test Witness", "days": "7"},
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert b"Asset Transferred successfully" in response.data

    def test_asset_status_becomes_borrowed(self, admin_client, app):
        """After a transfer, the asset's status in the DB should be 'Borrowed'."""
        asset_id = _get_available_laptop_id(app)

        admin_client.post(
            f"/transfer/{asset_id}",
            data={"witness_name": "Jane", "days": "3"},
            follow_redirects=True,
        )

        with app.app_context():
            asset = db.session.get(Asset, asset_id)
            assert asset.status == "Borrowed"

    def test_transfer_creates_transaction_record(self, admin_client, app):
        """A transfer should create a new Transaction record in the database."""
        asset_id = _get_available_laptop_id(app)

        before_count = 0
        with app.app_context():
            before_count = Transaction.query.filter_by(asset_id=asset_id, return_date=None).count()

        admin_client.post(
            f"/transfer/{asset_id}",
            data={"witness_name": "Witness A", "days": "5"},
            follow_redirects=True,
        )

        with app.app_context():
            after_count = Transaction.query.filter_by(asset_id=asset_id, return_date=None).count()
            # At least one open transaction should exist now
            assert after_count >= 1

    def test_transfer_closes_previous_open_transaction(self, admin_client, app):
        """Transferring an already-Borrowed asset should close the old transaction."""
        asset_id = _get_available_laptop_id(app)

        # First borrow
        admin_client.post(
            f"/transfer/{asset_id}",
            data={"witness_name": "First Borrower", "days": "2"},
            follow_redirects=True,
        )

        # Second borrow (chain of custody)
        admin_client.post(
            f"/transfer/{asset_id}",
            data={"witness_name": "Second Borrower", "days": "4"},
            follow_redirects=True,
        )

        with app.app_context():
            # There should be exactly ONE open (return_date=None) transaction
            open_txs = Transaction.query.filter_by(
                asset_id=asset_id, return_date=None
            ).all()
            assert len(open_txs) == 1

    def test_history_limit_enforced(self, admin_client, app):
        """After more than 3 borrows, old transactions should be pruned."""
        asset_id = _get_available_laptop_id(app)

        # Perform 4 borrows
        for i in range(4):
            admin_client.post(
                f"/transfer/{asset_id}",
                data={"witness_name": f"Witness {i}", "days": "1"},
                follow_redirects=True,
            )

        with app.app_context():
            total_txs = Transaction.query.filter_by(asset_id=asset_id).count()
            assert total_txs <= 3

    def test_transfer_nonexistent_asset_returns_404(self, admin_client):
        """Transferring a non-existent asset ID should return 404."""
        response = admin_client.post(
            "/transfer/99999",
            data={"witness_name": "Nobody", "days": "1"},
        )
        assert response.status_code == 404

    def test_regular_user_can_also_borrow(self, regular_client, app):
        """Regular users (not just admins) should be allowed to borrow assets."""
        asset_id = _get_available_laptop_id(app)

        response = regular_client.post(
            f"/transfer/{asset_id}",
            data={"witness_name": "Witness", "days": "2"},
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert b"Asset Transferred successfully" in response.data


class TestHistoryPage:
    """Tests for the GET /history route."""

    def test_history_page_loads(self, admin_client):
        """GET /history should return 200 with the transaction history table."""
        response = admin_client.get("/history")
        assert response.status_code == 200

    def test_history_requires_login(self, client):
        """GET /history without login should redirect to /login."""
        response = client.get("/history", follow_redirects=True)
        assert response.status_code == 200
        assert b"username" in response.data.lower()
        assert b"password" in response.data.lower()

    def test_history_filter_by_category(self, admin_client, app):
        """GET /history?category=<id> should filter transactions."""
        with app.app_context():
            cat = Category.query.filter_by(name="Electronics").first()
            cat_id = cat.id

        response = admin_client.get(f"/history?category={cat_id}")
        assert response.status_code == 200
