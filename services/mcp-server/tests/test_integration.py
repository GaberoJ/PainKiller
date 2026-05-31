import pytest
from unittest.mock import AsyncMock
from src.mcp_handler import MCPHandler
from src.game_client import GameClient

@pytest.mark.asyncio
async def test_move_player_integration():
    mock_client = AsyncMock(spec=GameClient)
    mock_client.move_player.return_value = {"position": {"x": 10, "y": 10}, "message": "moved"}
    
    handler = MCPHandler(game_client=mock_client)
    
    request = {
        "method": "tools/call",
        "params": {
            "name": "move_player",
            "arguments": {"direction": "up"}
        }
    }
    
    response = await handler.handle_request(request)
    
    result_content = response["result"]["content"][0]["text"]
    assert "moved" in result_content
    mock_client.move_player.assert_awaited_once_with("up")

@pytest.mark.asyncio
async def test_get_state_integration():
    mock_client = AsyncMock(spec=GameClient)
    mock_client.get_state.return_value = {"turn": 1, "player": {"hp": 100}}
    
    handler = MCPHandler(game_client=mock_client)
    
    request = {
        "method": "tools/call",
        "params": {
            "name": "get_player_state",
            "arguments": {}
        }
    }
    
    response = await handler.handle_request(request)
    
    result_content = response["result"]["content"][0]["text"]
    assert "100" in result_content
    mock_client.get_state.assert_awaited_once()