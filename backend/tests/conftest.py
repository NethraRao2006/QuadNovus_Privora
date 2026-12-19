import shutil
import sys

import pytest

ROOT = __import__("pathlib").Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from adapters.seed_data import SeedDataAdapters
from app import create_app
from store import SQLiteStore


@pytest.fixture
def workspace(tmp_path):
    seed_app = tmp_path / "seed_app"
    shutil.copytree(ROOT / "seed_app", seed_app)
    state_db = tmp_path / "data" / "consenttrace.db"
    store = SQLiteStore(state_db)
    adapters = SeedDataAdapters(seed_app)
    app = create_app(
        test_config={
            "TESTING": True,
            "DEMO_MODE": True,
            "STORAGE_MODE": "sqlite_demo",
            "SEED_APP": str(seed_app),
            "STATE_DB": str(state_db),
            "SECRET_KEY": "test-key",
        },
        store=store,
        adapters=adapters,
    )
    return {
        "app": app,
        "client": app.test_client(),
        "store": store,
        "adapters": adapters,
        "state_db": state_db,
        "seed_app": seed_app,
    }


def login(client, role):
    response = client.post("/api/auth/demo-login", json={"role": role})
    assert response.status_code == 200
    return response.get_json()["user"]


@pytest.fixture
def login_as():
    return login
