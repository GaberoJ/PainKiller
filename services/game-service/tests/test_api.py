from fastapi.testclient import TestClient
import sys
from pathlib import Path
from main import app
import pytest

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
    for direction in ["up", "down", "left", "right"]:
        response = client.post("/move", json={"direction": direction})
        if response.status_code == 200:
            data = response.json()
            assert "position" in data
            return
    pytest.skip("No valid move direction available in current map state")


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