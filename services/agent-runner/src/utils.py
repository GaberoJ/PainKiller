import asyncio
import logging
import json
from collections import deque
from dataclasses import dataclass
from typing import List, Dict, Any, Optional, Tuple
from logger import ToolCallLogger

logger = logging.getLogger(__name__)

class Utils:
    def __init__(
        self,
        mcp_client,
        llm_client,
        retry_attempts,
        retry_backoff,
    ):
        self.mcp_client = mcp_client
        self.llm_client = llm_client

        self.retry_attempts = retry_attempts
        self.retry_backoff = retry_backoff

        self.tool_call_logger = ToolCallLogger()

    async def safe_call_tool(self, name: str, arguments: Dict[str, Any]) -> Optional[dict]:
        for attempt in range(1, self.retry_attempts + 1):
            try:
                raw_result = await self.mcp_client.call_tool(name, arguments)
                result = self._unwrap_mcp_result(raw_result)
                try:
                    self.tool_call_logger.log_tool_call(
                        tool_name=name,
                        arguments=arguments,
                        result=result,
                    )
                except Exception as log_error:
                    logger.error(f"Failed to log tool call: {log_error}")

                return result
            except Exception as e:
                logger.error(
                    f"Tool call failed "
                    f"(attempt {attempt}/{self.retry_attempts}): {e}"
                )
                if attempt < self.retry_attempts:
                    await asyncio.sleep(self.retry_backoff)

        logger.error(f"All retry attempts failed for tool '{name}'. Skipping turn.")
        return None
    
    def _retry_with_error_context(
        self,
        state: dict,
        invalid_action: Dict[str, Any],
        reason: str,
    ) -> Optional[Dict[str, Any]]:
        """
        One short repair attempt: ask for a different choice, explicitly showing the failure.
        """
        try:
            state = {
                "mode": "repair",
                "error": reason,
                "invalid_action": invalid_action,
                "state": state,
            }
            repaired = self.llm_client.call(state, max_tokens=250)
            return repaired
        except Exception as e:
            logger.warning(f"Repair attempt failed: {e}")
            return None
    
    def _unwrap_mcp_result(self, mcp_response: Any) -> dict:
        """Unwrap standard MCP tool tool_call response content"""
        if not mcp_response or not isinstance(mcp_response, dict):
            return {}

        if "content" in mcp_response and isinstance(mcp_response["content"], list):
            for block in mcp_response["content"]:
                if block.get("type") == "text":
                    text = block.get("text", "{}")
                    try:
                        return json.loads(text)
                    except json.JSONDecodeError:
                        logger.error(f"Failed to parse inner text as JSON: {text}")
                        return {}

        return mcp_response
    
    def _normalize_position(self, pos: Any) -> Tuple[int, int]:
        return pos.get("x", 0), pos.get("y", 0)
    
    def _occupied_positions(self, player_state: Dict[str, Any], mobs: List[Dict[str, Any]]) -> set[Tuple[int, int]]:
        occupied: set[Tuple[int, int]] = set()

        px, py = self._normalize_position(player_state.get("position"))
        occupied.add((px, py))

        for m in mobs:
            mx, my = self._normalize_position(m.get("position"))
            occupied.add((mx, my))

        return occupied
    
    def _is_walkable(self, x: int, y: int, game_map: dict) -> bool:
        just_map = game_map.get("map")
        width = just_map.get("width", 0)
        height = just_map.get("height", 0)
        if x < 0 or y < 0 or x >= width or y >= height:
            return False

        walls = just_map.get("walls", [])
        doors = just_map.get("doors", [])
        
        for door in doors:
            dx, dy = self._normalize_position(door.get("position", {}))
            if dx == x and dy == y and door.get("is_open", False):
                return True

        return not bool(walls[y][x])
    
    def calculate_distance(self, pos1: Any, pos2: Any) -> int:
        x1, y1 = self._normalize_position(pos1)
        x2, y2 = self._normalize_position(pos2)
        return abs(x1 - x2) + abs(y1 - y2)
    
    def _adjacent(self, a: dict, b: dict) -> bool:
        ax, ay = self._normalize_position(a)
        bx, by = self._normalize_position(b)
        return abs(ax - bx) + abs(ay - by) == 1
    
    def _get_affected_positions(self, center: Tuple[int, int], pattern: str, width: int, height: int) -> List[Tuple[int, int]]:
        cx, cy = center
        positions = []
        if pattern == "single":
            positions.append((cx, cy))
        elif pattern == "line_3":
            for dx in [-1, 0, 1]:
                positions.append((cx + dx, cy))
        elif pattern == "circle_2":
            for dx in range(-2, 3):
                for dy in range(-2, 3):
                    if abs(dx) + abs(dy) <= 2:
                        positions.append((cx + dx, cy + dy))
        elif pattern == "cross_3":
            for d in range(-3, 4):
                positions.append((cx + d, cy))
                positions.append((cx, cy + d))
        elif pattern == "3x3":
            for dx in range(-1, 2):
                for dy in range(-1, 2):
                    positions.append((cx + dx, cy + dy))
        elif pattern == "line_4":
            for dx in range(-2, 3):
                positions.append((cx + dx, cy))
        return [(x, y) for x, y in positions if 0 <= x < width and 0 <= y < height]
    
    def _has_line_of_sight(self, pos: dict, to_x: int, to_y: int, game_map: dict) -> bool:
        from_x, from_y = self._normalize_position(pos)
        if from_x == to_x and from_y == to_y:
            return True
        dx = to_x - from_x
        dy = to_y - from_y
        step_x = 1 if dx > 0 else -1 if dx < 0 else 0
        step_y = 1 if dy > 0 else -1 if dy < 0 else 0
        steps = max(abs(dx), abs(dy))
        x = from_x
        y = from_y
        for _ in range(steps):
            x += step_x
            y += step_y
            if x == to_x and y == to_y:
                return True
            if not self._is_walkable(x, y, game_map):
                return False
        return True
    
    def _get_cells_in_range(self, pos: dict, cells_range: int, width: int, height: int) -> list[tuple[int, int]]:
        px, py = self._normalize_position(pos)
        cells = []
        for x in range(width):
            for y in range(height):
                if abs(px - x) + abs(py - y) <= cells_range:
                    cells.append((x, y))
        return cells
    
    def _get_skill_targets(self, pos: dict, skill: dict, enemies: list[dict], game_map) -> dict:
        just_map = game_map.get("map")
        width = just_map.get("width", 0)
        height = just_map.get("height", 0)
        targets = []
        skill_range = skill.get("range", 1)
        cells_in_range = self._get_cells_in_range(pos, skill_range, width, height)
        for tx, ty in cells_in_range:
            if not self._has_line_of_sight(pos, tx, ty, game_map):
                continue

            affected = set(self._get_affected_positions(
                center=(tx, ty),
                pattern=skill["aoe_pattern"],
                width=width,
                height=height,
            ))

            victims_count=0
            for enemy in enemies:
                epos = (enemy["position"]["x"], enemy["position"]["y"])
                if epos in affected:
                    victims_count+=1

            if victims_count==0:
                continue

            targets.append(
                {
                    "target_x": tx, 
                    "target_y": ty,
                    "total_damage": victims_count * skill["damage"],
                }
            )
        targets.sort(key=lambda t: t["total_damage"])
        return targets[-1] if targets else {}
    
    def _get_available_directions(self, player_state: dict, mobs: list, pos: dict, game_map: dict) -> list:
        x, y = self._normalize_position(pos)

        directions = {
            "up": (x, y - 1),
            "down": (x, y + 1),
            "left": (x - 1, y),
            "right": (x + 1, y),
        }
        
        available = []
        occupied = self._occupied_positions(player_state, mobs)
        for direction, (new_x, new_y) in directions.items():
            if self._is_walkable(new_x, new_y, game_map) and not (new_x, new_y) in occupied:
                available.append(direction)
        return available