"""
test_assets.py — Integration tests for asset CRUD routes.

These tests verify that:
  - The dashboard loads correctly for logged-in users.
  - Admins can add, edit, and delete assets.
  - Regular users are blocked from admin-only actions.
  - Filtering the asset list by status and category works.
"""
from app import db
from app.models import Asset, Category


class TestDashboard:
    """Tests for the main dashboard / index route."""

    def test_dashboard_loads_for_admin(self, admin_client):
        """GET / as admin should return 200 and display asset data."""
        response = admin_client.get("/")
        assert response.status_code == 200
        # Seeded assets should appear somewhere in the page
        assert b"Laptop" in response.data
        assert b"Office Chair" in response.data

    def test_dashboard_loads_for_regular_user(self, regular_client):
        """GET / as a regular user should also return 200."""
        response = regular_client.get("/")
        assert response.status_code == 200

    def test_filter_available(self, admin_client):
        """GET /?filter=available should show only Available assets."""
        response = admin_client.get("/?filter=available")
        assert response.status_code == 200
        assert b"Laptop" in response.data          # seeded as Available
        assert b"Office Chair" not in response.data # seeded as Borrowed

    def test_filter_borrowed(self, admin_client):
        """GET /?filter=borrowed should show only Borrowed assets."""
        response = admin_client.get("/?filter=borrowed")
        assert response.status_code == 200
        assert b"Office Chair" in response.data    # seeded as Borrowed
        assert b"Laptop" not in response.data      # seeded as Available

    def test_filter_by_category(self, admin_client, app):
        """GET /?category=<id> should only show assets in that category."""
        with app.app_context():
            cat = Category.query.filter_by(name="Electronics").first()
            cat_id = cat.id

        response = admin_client.get(f"/?category={cat_id}")
        assert response.status_code == 200
        assert b"Laptop" in response.data
        assert b"Office Chair" not in response.data


class TestAddAsset:
    """Tests for the POST /add route."""

    def test_admin_can_add_asset(self, admin_client, app):
        """Admin POSTing a complete form should create a new Asset."""
        with app.app_context():
            cat = Category.query.filter_by(name="Electronics").first()
            cat_id = cat.id

        response = admin_client.post(
            "/add",
            data={
                "unique_id": "TEST-CRUD-001",
                "name": "Test Projector",
                "owner": "AV Dept",
                "category_option": str(cat_id),
            },
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert b"Asset Added successfully" in response.data

        # Verify in DB
        with app.app_context():
            asset = Asset.query.filter_by(unique_id="TEST-CRUD-001").first()
            assert asset is not None
            assert asset.name == "Test Projector"
            assert asset.status == "Available"

    def test_add_asset_with_new_category(self, admin_client, app):
        """Admin should be able to create a brand-new category while adding an asset."""
        response = admin_client.post(
            "/add",
            data={
                "unique_id": "TEST-CRUD-002",
                "name": "Whiteboard",
                "owner": "Meeting Room",
                "category_option": "NEW",
                "new_category_name": "Stationery",
            },
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert b"Asset Added successfully" in response.data

        with app.app_context():
            cat = Category.query.filter_by(name="Stationery").first()
            assert cat is not None

    def test_add_asset_missing_fields_shows_error(self, admin_client):
        """POSTing incomplete data should flash a validation error."""
        response = admin_client.post(
            "/add",
            data={"name": "", "owner": "", "category_option": "", "unique_id": ""},
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert b"Please fill in" in response.data

    def test_regular_user_can_add_asset(self, regular_client, app):
        """Regular (non-admin) users should also be allowed to add a single asset."""
        with app.app_context():
            cat = Category.query.filter_by(name="Furniture").first()
            cat_id = cat.id

        response = regular_client.post(
            "/add",
            data={
                "unique_id": "USER-ADD-001",
                "name": "Standing Desk",
                "owner": "Dev Team",
                "category_option": str(cat_id),
            },
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert b"Asset Added successfully" in response.data


class TestDeleteAsset:
    """Tests for the POST /delete/<id> route."""

    def test_admin_can_delete_asset(self, admin_client, app):
        """Admin should be able to delete an existing asset."""
        # First create a temporary asset to delete
        with app.app_context():
            cat = Category.query.filter_by(name="Electronics").first()
            temp = Asset(
                unique_id="DEL-TEST-001",
                name="Temp Item",
                owner="Test",
                category=cat,
            )
            db.session.add(temp)
            db.session.commit()
            asset_id = temp.id

        response = admin_client.post(
            f"/delete/{asset_id}", follow_redirects=True
        )
        assert response.status_code == 200
        assert b"Asset safely deleted" in response.data

        with app.app_context():
            assert db.session.get(Asset, asset_id) is None

    def test_regular_user_cannot_delete_asset(self, regular_client, app):
        """Regular users should receive an Unauthorized error when deleting."""
        with app.app_context():
            # Use the seeded Laptop asset
            laptop = Asset.query.filter_by(unique_id="EL-001").first()
            asset_id = laptop.id

        response = regular_client.post(
            f"/delete/{asset_id}", follow_redirects=True
        )
        assert response.status_code == 200
        assert b"Unauthorized" in response.data

    def test_delete_nonexistent_asset_returns_404(self, admin_client):
        """Deleting an asset ID that doesn't exist should return 404."""
        response = admin_client.post("/delete/99999", follow_redirects=False)
        assert response.status_code == 404


class TestExport:
    """Tests for the CSV export endpoints."""

    def test_export_inventory_returns_csv(self, admin_client):
        """GET /export/inventory should return a CSV file attachment."""
        response = admin_client.get("/export/inventory")
        assert response.status_code == 200
        assert "text/csv" in response.content_type
        # CSV header row should be present
        assert b"Asset Name" in response.data

    def test_export_history_returns_csv(self, admin_client):
        """GET /export/history should return a CSV file attachment."""
        response = admin_client.get("/export/history")
        assert response.status_code == 200
        assert "text/csv" in response.content_type
        assert b"Borrower" in response.data
