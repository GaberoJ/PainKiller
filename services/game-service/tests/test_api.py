import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_get_player():
    response = client.get("/player")
    assert response.status_code == 200
    data = response.json()
    assert data["hp"] == 100
    assert data["position"] == {"x": 0, "y": 0}
    assert isinstance(data["inventory"], list)


def test_move_valid():
    response = client.post("/move", json={"direction": "right"})
    assert response.status_code == 200
    data = response.json()
    assert data["position"]["x"] == 1
    assert data["message"] == "moved"


def test_move_invalid():
    response = client.post("/move", json={"direction": "upward"})
    assert response.status_code == 400
    assert response.json()["detail"] == "invalid direction"


def test_attack_and_pick():
    response = client.get("/player")
    assert response.status_code == 200

    attack_response = client.post("/attack", json={"mob_id": 1})
    assert attack_response.status_code == 200
    attack_data = attack_response.json()
    assert attack_data["mob_id"] == 1
    assert attack_data["damage"] == 10
    assert attack_data["mob_hp"] == 20

    pick_response = client.post("/pick", json={"item_id": 1})
    assert pick_response.status_code == 200
    pick_data = pick_response.json()
    assert any(item["name"] == "potion" for item in pick_data["inventory"])


def test_map():
    response = client.get("/map")
    assert response.status_code == 200
    data = response.json()
    assert data["width"] == 10
    assert data["height"] == 10
    assert isinstance(data["rooms"], list)
    assert isinstance(data["mobs"], list)
    assert isinstance(data["items"], list)
