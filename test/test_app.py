import pytest
from app import create_app, validate

GOOD = {"farmer": "Ravi", "product": "Tomatoes", "quantity_kg": 100,
        "price_per_kg": 2.5, "country": "India"}


@pytest.fixture
def client(tmp_path):
    app = create_app(str(tmp_path / "test.db"))
    app.config["TESTING"] = True
    return app.test_client()


# ---- Unit tests ----
def test_validate_accepts_good_data():

    assert validate(GOOD) is None

def test_validate_rejects_negative_price():
    assert validate({**GOOD, "price_per_kg": -1}) is not None

def test_create_listing(client):
    res = client.post("/api/listings", json=GOOD)
    assert res.status_code == 201
    assert res.get_json()["id"] == 1

def test_create_rejects_missing_field(client):
    res = client.post("/api/listings", json={**GOOD, "product": ""})
    assert res.status_code == 400

def test_read_listings_and_search(client):
    client.post("/api/listings", json=GOOD)

    client.post("/api/listings", json={**GOOD, "product": "Rice"})
    assert len(client.get("/api/listings").get_json()) == 2
    found = client.get("/api/listings?search=rice").get_json()
    assert len(found) == 1 and found[0]["product"] == "Rice"

def test_update_listing(client):
    client.post("/api/listings", json=GOOD)
    res = client.put("/api/listings/1", json={**GOOD, "price_per_kg": 3.0})
    assert res.status_code == 200
    assert client.get("/api/listings").get_json()[0]["price_per_kg"] == 3.0

def test_update_missing_returns_404(client):
    assert client.put("/api/listings/99", json=GOOD).status_code == 404

def test_delete_listing(client):
    client.post("/api/listings", json=GOOD)

    assert client.delete("/api/listings/1").status_code == 200
    assert client.get("/api/listings").get_json() == []


# ---- Integration test: page + API together ----
def test_integration_page_and_api(client):
    page = client.get("/")
    assert page.status_code == 200
    assert b"Budding Kissan" in page.data
    assert b"/static/app.js" in page.data
    assert client.get("/static/app.js").status_code == 200

    assert client.post("/api/listings", json=GOOD).status_code == 201
    assert client.get("/api/listings").get_json()[0]["product"] == "Tomatoes"
    assert client.put("/api/listings/1", json={**GOOD, "quantity_kg": 50}).status_code == 200
    assert client.delete("/api/listings/1").status_code == 200

    assert client.get("/api/listings").get_json() == []