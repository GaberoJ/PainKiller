# services/mcp-server/src/mcp_handler.py

import json
import httpx
import logging
from typing import Any, Dict, Optional
from src.tools import get_tools
from src.game_client import GameClient

logger = logging.getLogger(__name__)

class MCPHandler:
    def __init__(self, game_client: GameClient):
        self.game_client = game_client

    async def handle_request(self, request: Dict[str, Any], client_type: str = "player", mob_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
        method = request.get("method")
        req_id = request.get("id")
        params = request.get("params", {})

        if method == "initialize":
            result = self._handle_initialize()
        elif method == "tools/list":
            result = {"tools": get_tools(client_type)}
        elif method == "tools/call":
            if client_type == "mob":
                result = await self._handle_mob_tools_call(params, mob_id)
            else:
                result = await self._handle_player_tools_call(params)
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

    async def _handle_player_tools_call(self, params: Dict[str, Any]) -> Dict[str, Any]:
        tool_name = params.get("name")
        arguments = params.get("arguments", {})

        try:
            if tool_name == "get_player_state":
                state = await self.game_client.get_state()
                result = state.get("player", {})
            elif tool_name == "get_map":
                state = await self.game_client.get_state()
                result = {
                    "map": state.get("map", {}),
                    "mobs": state.get("mobs", []),
                    "items": state.get("items", [])
                }
            elif tool_name == "move_player":
                direction = arguments.get("direction")
                result = await self.game_client.move_player(direction)
            elif tool_name == "attack_mob":
                result = await self.game_client.attack_mob(arguments.get("mob_id"))
            elif tool_name == "use_skill":
                result = await self.game_client.use_skill(arguments.get("skill_id"), arguments.get("target_x"), arguments.get("target_y"))
            elif tool_name == "use_item":
                result = await self.game_client.use_item(arguments.get("item_id"))
            elif tool_name == "defend":
                result = await self.game_client.defend()
            elif tool_name == "skip_turn":
                result = await self.game_client.skip_turn()
            elif tool_name == "end_turn":
                result = await self.game_client.end_turn()
            else:
                return {"content": [{"type": "text", "text": f"Error: unknown player tool '{tool_name}'"}], "isError": True}

            return {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}], "isError": False}
        except Exception as e:
            return {"content": [{"type": "text", "text": f"Error: {str(e)}"}], "isError": True}

    async def _handle_mob_tools_call(self, params: Dict[str, Any], mob_id: int) -> Dict[str, Any]:
        tool_name = params.get("name")
        arguments = params.get("arguments", {})

        try:
            state = await self.game_client.get_state()
            current_mob = next((m for m in state.get("mobs", []) if m["id"] == mob_id), None)
            
            if not current_mob:
                return {"content": [{"type": "text", "text": f"Error: Mob with ID {mob_id} is dead or not found"}], "isError": True}

            if tool_name == "get_mob_state":
                return {"content": [{"type": "text", "text": json.dumps(current_mob, ensure_ascii=False)}], "isError": False}

            elif tool_name == "get_map":
                result = {
                    "map": state.get("map", {}),
                    "player_position": state.get("player", {}).get("position"),
                    "allies": [m for m in state.get("mobs", []) if m["id"] != mob_id]
                }
                return {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}], "isError": False}

            elif tool_name == "mob_attack":
                result = {"action": "attack"}
            elif tool_name == "mob_move":
                tx = arguments.get("target_x")
                ty = arguments.get("target_y")                
                curr_pos = current_mob.get("position", [0, 0])
                cx, cy = curr_pos[0], curr_pos[1]                
                if abs(tx - cx) > 1 or abs(ty - cy) > 1:
                    return {
                        "content": [{
                            "type": "text", 
                            "text": f"Error: Invalid move. You are at [{cx}, {cy}]. You can only step into an adjacent cell. You tried to jump to [{tx}, {ty}]."
                        }], 
                        "isError": True
                    }
                result = {"action": "move", "new_position": [tx, ty]}
            elif tool_name == "mob_heal":
                result = {"action": "heal", "target_mob_id": arguments.get("target_mob_id")}
            elif tool_name == "mob_empower":
                result = {"action": "empower", "target_mob_id": arguments.get("target_mob_id")}
            else:
                return {"content": [{"type": "text", "text": f"Error: unknown mob tool '{tool_name}'"}], "isError": True}

            return {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}], "isError": False}

        except Exception as e:
            return {"content": [{"type": "text", "text": f"Error: {str(e)}"}], "isError": True}