import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock
from src.main import app
from src.mcp_handler import MCPHandler

client = TestClient(app)

def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

def test_rpc_tools_list():
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/list",
        "params": {}
    }
    pass