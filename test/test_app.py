import pytest
import requests
from unittest.mock import patch
from app import create_app, validate

GOOD = {"farmer": "Ravi", "product": "Tomatoes", "quantity_kg": 100,
        "price_per_kg": 2.5, "country": "India"}


@pytest.fixture
def client(tmp_path):
    app = create_app(str(tmp_path / "test.db"))
    app.config["TESTING"] = True
    return app.test_client()


def test_validate_accepts_good_data():
    assert validate(GOOD) is None

def test_validate_rejects_negative_price():
    assert validate({**GOOD, "price_per_kg": -1}) is not None

def test_create_listing(client):
    res = client.post("/api/listings", json=GOOD)
    assert res.status_code == 201
    assert res.get_json()["id"] == 1

def test_create_rejects_missing_field(client):
    assert client.post("/api/listings", json={**GOOD, "product": ""}).status_code == 400

def test_read_listings_and_search(client):
    client.post("/api/listings", json=GOOD)
    client.post("/api/listings", json={**GOOD, "product": "Rice"})
    assert len(client.get("/api/listings").get_json()) == 2
    found = client.get("/api/listings?search=rice").get_json()
    assert len(found) == 1 and found[0]["product"] == "Rice"

def test_update_listing(client):
    client.post("/api/listings", json=GOOD)
    assert client.put("/api/listings/1", json={**GOOD, "price_per_kg": 3.0}).status_code == 200
    assert client.get("/api/listings").get_json()[0]["price_per_kg"] == 3.0

def test_update_missing_returns_404(client):
    assert client.put("/api/listings/99", json=GOOD).status_code == 404

def test_delete_listing(client):
    client.post("/api/listings", json=GOOD)
    assert client.delete("/api/listings/1").status_code == 200
    assert client.get("/api/listings").get_json() == []

def test_integration_page_and_api(client):
    page = client.get("/")
    assert page.status_code == 200
    assert b"Budding Kissan" in page.data
    assert client.get("/static/app.js").status_code == 200
    assert client.post("/api/listings", json=GOOD).status_code == 201
    assert client.delete("/api/listings/1").status_code == 200

def test_convert_listing_uses_exchange_rate(client):
    client.post("/api/listings", json=GOOD)
    with patch("app.get_rate", return_value=90.0):
        data = client.get("/api/listings/1/convert?to=INR").get_json()
    assert data["price_per_kg"] == 225.0
    assert data["total_stock_value"] == 22500.0

def test_convert_missing_listing_returns_404(client):
    assert client.get("/api/listings/99/convert?to=INR").status_code == 404

def test_convert_handles_api_failure(client):
    client.post("/api/listings", json=GOOD)
    with patch("app.get_rate", side_effect=requests.RequestException):
        assert client.get("/api/listings/1/convert?to=INR").status_code == 502


def test_get_rate_falls_back_to_backup_service():
    import app as app_module

    class Fake:
        def __init__(self, data, fail=False):
            self.data, self.fail = data, fail
        def raise_for_status(self):
            if self.fail:
                raise requests.RequestException("down")
        def json(self):
            return self.data

    calls = []
    def fake_get(url, **kwargs):
        calls.append(url)
        if "frankfurter" in url:
            return Fake({}, fail=True)
        return Fake({"rates": {"INR": 95.5}})

    with patch("app.requests.get", side_effect=fake_get):
        assert app_module.get_rate("INR") == 95.5
    assert len(calls) == 2


def test_rate_endpoint_returns_rate(client):
    with patch("app.get_rate", return_value=90.0):
        data = client.get("/api/rate?to=INR").get_json()
    assert data == {"currency": "INR", "rate": 90.0}

def test_rate_endpoint_eur_is_one(client):
    assert client.get("/api/rate?to=EUR").get_json()["rate"] == 1.0

def test_rate_endpoint_failure_returns_502(client):
    with patch("app.get_rate", side_effect=requests.RequestException("down")):
        assert client.get("/api/rate?to=INR").status_code == 502