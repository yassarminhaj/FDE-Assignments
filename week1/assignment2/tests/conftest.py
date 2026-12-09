import shutil
from pathlib import Path

import pytest

from app import inventory_service

FIXTURE_CSV = Path(__file__).parent / "data" / "inventory.csv"
REAL_CSV = inventory_service.CSV_PATH


@pytest.fixture(autouse=True)
def isolate_from_real_csv(tmp_path, monkeypatch):
    """Point the service at a nonexistent file so no test can touch the real data."""
    monkeypatch.setattr(inventory_service, "CSV_PATH", tmp_path / "missing" / "inventory.csv")


@pytest.fixture
def data_file(tmp_path, monkeypatch):
    """A fresh temporary copy of the fixed test CSV, wired in as the service's CSV_PATH."""
    path = tmp_path / "inventory.csv"
    shutil.copyfile(FIXTURE_CSV, path)
    monkeypatch.setattr(inventory_service, "CSV_PATH", path)
    return path


@pytest.fixture
def client(data_file):
    """A test client whose app reads a temporary copy of the fixture CSV."""
    from fastapi.testclient import TestClient

    from app.main import app

    return TestClient(app, raise_server_exceptions=False)
