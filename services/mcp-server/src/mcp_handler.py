import json
import logging
from typing import Any, Dict, Optional
from src.tools import get_tools
from src.game_client import GameClient

logger = logging.getLogger(__name__)


class MCPHandler:
    def __init__(self, game_client: GameClient):
        self.game_client = game_client
        self.tools = get_tools()

    async def handle_request(self, request: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        method = request.get("method")
        req_id = request.get("id")
        params = request.get("params", {})

        if method == "initialize":
            result = self._handle_initialize()
        elif method == "tools/list":
            result = self._handle_tools_list()
        elif method == "tools/call":
            result = await self._handle_tools_call(params)
        else:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"}
            }

        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": result
        }

    def _handle_initialize(self) -> Dict[str, Any]:
        return {
            "protocolVersion": "0.1.0",
            "capabilities": {"tools": {}}
        }

    def _handle_tools_list(self) -> Dict[str, Any]:
        return {"tools": self.tools}

    async def _handle_tools_call(self, params: Dict[str, Any]) -> Dict[str, Any]:
        tool_name = params.get("name")
        arguments = params.get("arguments", {})

        try:
            if tool_name == "get_player_state":
                result = await self.game_client.get_player_state()
            elif tool_name == "move_player":
                direction = arguments.get("direction")
                if not direction or direction not in ["up", "down", "left", "right"]:
                    return {"content": [{"type": "text", "text": f"Error: invalid direction '{direction}'"}], "isError": True}
                result = await self.game_client.move_player(direction)
            elif tool_name == "attack_mob":
                mob_id = arguments.get("mob_id")
                if mob_id is None:
                    return {"content": [{"type": "text", "text": "Error: missing mob_id"}], "isError": True}
                result = await self.game_client.attack_mob(mob_id)
            elif tool_name == "pick_item":
                item_id = arguments.get("item_id")
                if item_id is None:
                    return {"content": [{"type": "text", "text": "Error: missing item_id"}], "isError": True}
                result = await self.game_client.pick_item(item_id)
            elif tool_name == "get_map":
                result = await self.game_client.get_map()
            else:
                return {"content": [{"type": "text", "text": f"Error: unknown tool '{tool_name}'"}], "isError": True}

            return {
                "content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}],
                "isError": False
            }

        except Exception as e:
            logger.error(f"Tool call failed: {e}")
            return {
                "content": [{"type": "text", "text": f"Error: {str(e)}"}],
                "isError": True
            }