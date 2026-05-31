import pytest
from unittest.mock import AsyncMock
from src.mcp_handler import MCPHandler
from src.game_client import GameClient
import json

@pytest.mark.asyncio
async def test_handle_get_player_state_real_structure():
    mock_client = AsyncMock(spec=GameClient)
    mock_client.get_state.return_value = {
        "player": {
            "hp": 85,
            "max_hp": 100,
            "position": {"x": 10, "y": 10},
            "fury": 5,
            "max_fury": 10,
            "sin": 2,
            "armor": 0
        }
    }
    
    handler = MCPHandler(mock_client)
    
    request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": "get_player_state",
            "arguments": {}
        }
    }
    
    response = await handler.handle_request(request)
    
    result_text = response["result"]["content"][0]["text"]
    result_data = json.loads(result_text)
    
    assert result_data["hp"] == 85
    assert result_data["position"]["x"] == 10
    mock_client.get_state.assert_called_once()

@pytest.mark.asyncio
async def test_handle_attack_mob_real_structure():
    mock_client = AsyncMock(spec=GameClient)
    mock_client.attack_mob.return_value = {
        "damage": 5,
        "mob_hp": 7,
        "mob_killed": False,
        "message": "Hit gnarl_hound for 5 damage"
    }
    
    handler = MCPHandler(mock_client)
    
    request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": "attack_mob",
            "arguments": {"mob_id": 1}
        }
    }
    
    response = await handler.handle_request(request)
    
    result_text = response["result"]["content"][0]["text"]
    result_data = json.loads(result_text)
    
    assert result_data["damage"] == 5
    assert "Hit gnarl_hound" in result_data["message"]
    mock_client.attack_mob.assert_awaited_once_with(1)