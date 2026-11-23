import time

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings


@pytest.fixture(scope="module")
def client():
    get_settings.cache_clear()
    from main import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.mark.integration
def test_search_endpoint_latency(client):
    start = time.perf_counter()
    response = client.get("/api/v1/search", params={"q": "sweatpants", "limit": 3})
    elapsed_ms = (time.perf_counter() - start) * 1000

    # Search may be empty if index is cold, but endpoint should respond.
    assert response.status_code == 200
    payload = response.json()
    assert "results" in payload
    assert elapsed_ms < 15000
