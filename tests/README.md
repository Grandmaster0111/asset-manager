# Asset Manager — Test Suite

This folder contains all automated tests for the Asset Manager Flask application.

## Test Files

| File | Type | What It Tests |
|------|------|---------------|
| `conftest.py` | Fixtures | Shared test app, database setup, and login helpers |
| `test_models.py` | Unit | Database models — creation, defaults, uniqueness |
| `test_auth.py` | Integration | Login, logout, and `@require_auth` route protection |
| `test_assets.py` | Integration | Add, delete, filter assets + CSV export |
| `test_transactions.py` | Integration | Borrow/transfer workflow, history page, history limit |

## How to Run

### Step 1 — Install test dependencies

```bash
pip install -r requirements-test.txt
```

### Step 2 — Run all tests

```bash
# From the root of the project (asset_mg/)
pytest
```

### Step 3 — Common useful options

```bash
# Run a specific test file
pytest tests/test_auth.py

# Run a specific test class
pytest tests/test_assets.py::TestAddAsset

# Run a specific single test
pytest tests/test_auth.py::TestLogin::test_login_with_correct_credentials

# Show print() output during tests
pytest -s

# Stop at the first failure
pytest -x
```

## Key Design Decisions

- **In-memory SQLite**: Tests use `sqlite:///:memory:` so your real database (`instance/assets_final_secure.db` and `instance/users.db`) is **never touched**.
- **CSRF disabled**: `WTF_CSRF_ENABLED = False` in `TestConfig` so POST requests work without generating a real token.
- **Seeded data**: `conftest.py` inserts an `admin` user, a `testuser`, two categories (Electronics, Furniture), and two assets (Laptop, Office Chair) before tests run.
- **Shared session app**: The Flask app is created once per test session for speed; each test operates against the same in-memory DB.
