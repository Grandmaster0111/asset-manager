"""
test_auth.py — Integration tests for authentication routes.

Covers: login success, login failure, logout, and the @require_auth
decorator that protects every page behind a login wall.
"""


class TestLogin:
    """Tests for the /login endpoint."""

    def test_login_page_loads(self, client):
        """GET /login should return 200 with the login form."""
        response = client.get("/login")
        assert response.status_code == 200
        # The login page has a username/password form input
        assert b"username" in response.data.lower()
        assert b"password" in response.data.lower()

    def test_login_with_correct_credentials(self, client):
        """POST /login with valid credentials should redirect to dashboard."""
        response = client.post(
            "/login",
            data={"username": "admin", "password": "admin123"},
            follow_redirects=True,
        )
        assert response.status_code == 200
        # After a successful login we land on the dashboard, not the login form
        assert b"logout" in response.data.lower() or b"assetmanager" in response.data.lower()

    def test_login_with_wrong_password(self, client):
        """POST /login with a wrong password should stay on the login page."""
        response = client.post(
            "/login",
            data={"username": "admin", "password": "wrongpassword"},
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert b"Invalid credentials" in response.data

    def test_login_with_nonexistent_user(self, client):
        """POST /login with a username that doesn't exist should fail."""
        response = client.post(
            "/login",
            data={"username": "ghost", "password": "doesntmatter"},
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert b"Invalid credentials" in response.data

    def test_login_with_empty_fields(self, client):
        """POST /login with empty fields should show an error, not crash."""
        response = client.post(
            "/login",
            data={"username": "", "password": ""},
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert b"Invalid credentials" in response.data


class TestLogout:
    """Tests for the /logout endpoint."""

    def test_logout_redirects_to_login(self, admin_client):
        """GET /logout should clear the session and redirect to /login."""
        response = admin_client.get("/logout", follow_redirects=True)
        assert response.status_code == 200
        # After logout we should be on the login page (has username/password inputs)
        assert b"username" in response.data.lower()
        assert b"password" in response.data.lower()

    def test_after_logout_dashboard_is_inaccessible(self, admin_client):
        """After logging out, accessing / should redirect back to /login."""
        admin_client.get("/logout")   # log out first
        response = admin_client.get("/", follow_redirects=True)
        assert response.status_code == 200
        # Should be back on the login page (has username/password inputs, no logout link)
        assert b"username" in response.data.lower()
        assert b"logout" not in response.data.lower()


class TestRequireAuth:
    """Tests that protected routes redirect unauthenticated users."""

    def test_index_requires_login(self, client):
        """GET / without a session should redirect to /login."""
        response = client.get("/", follow_redirects=True)
        assert response.status_code == 200
        # Unauthenticated users land on the login form
        assert b"username" in response.data.lower()
        assert b"password" in response.data.lower()

    def test_history_requires_login(self, client):
        """GET /history without a session should redirect to /login."""
        response = client.get("/history", follow_redirects=True)
        assert response.status_code == 200
        assert b"username" in response.data.lower()
        assert b"password" in response.data.lower()

    def test_export_inventory_requires_login(self, client):
        """GET /export/inventory without a session should redirect to /login."""
        response = client.get("/export/inventory", follow_redirects=True)
        assert response.status_code == 200
        assert b"username" in response.data.lower()
        assert b"password" in response.data.lower()
