from fastapi.testclient import TestClient
import sys
from pathlib import Path
from main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_get_state():
    response = client.get("/state")
    assert response.status_code == 200
    data = response.json()
    assert "player" in data
    assert "map" in data


def test_get_player():
    response = client.get("/player")
    assert response.status_code == 200
    data = response.json()
    assert data["hp"] == 100
    assert "position" in data
    assert isinstance(data["inventory"], list)


def test_move_valid():
    response = client.post("/move", json={"direction": "up"})
    assert response.status_code == 200
    data = response.json()
    assert "position" in data


def test_move_invalid():
    response = client.post("/move", json={"direction": "upward"})
    assert response.status_code == 400


def test_defend():
    response = client.post("/action/defend")
    assert response.status_code == 200
    data = response.json()
    assert "armor_gained" in data


def test_skip_turn():
    response = client.post("/action/skip_turn")
    assert response.status_code == 200
    data = response.json()
    assert "hp_recovered" in data


def test_reset():
    response = client.post("/reset", json={"seed": 99})
    assert response.status_code == 200
    data = response.json()
    assert data["seed"] == 99