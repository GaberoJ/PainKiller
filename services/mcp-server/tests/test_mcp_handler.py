import pytest
from unittest.mock import AsyncMock
from src.mcp_handler import MCPHandler
from src.game_client import GameClient

@pytest.mark.asyncio
async def test_handle_get_player_state():
    # 1. Создаем мок клиента
    mock_client = AsyncMock(spec=GameClient)
    # Задаем ожидаемый ответ
    mock_client.get_state.return_value = {
        "player": {"hp": 100, "armor": 5}
    }
    
    # 2. Инициализируем хендлер с моком
    handler = MCPHandler(mock_client)
    
    # 3. Эмулируем запрос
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
    
    # 4. Проверяем
    assert response["result"]["content"][0]["text"] == '{"hp": 100, "armor": 5}'
    mock_client.get_state.assert_called_once()

@pytest.mark.asyncio
async def test_handle_unknown_tool():
    handler = MCPHandler(AsyncMock())
    request = {
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/call",
        "params": {"name": "invalid_tool"}
    }
    
    response = await handler.handle_request(request)
    assert response["result"]["isError"] is True