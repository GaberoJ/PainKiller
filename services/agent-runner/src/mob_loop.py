import asyncio
import json
import logging
from collections import deque
from typing import Any, Dict, List, Optional, Tuple

from game_action import MobAction
from llm_client import LLMProvider
from logger import ToolCallLogger

logger = logging.getLogger(__name__)

class MobLoop:
    def __init__(
        self,
        mcp_client,
        llm_client: LLMProvider,
        retry_attempts: int = 2,
        retry_backoff: float = 1.0,
    ):
        self.mcp_client = mcp_client
        self.llm_client = llm_client

        self.retry_attempts = retry_attempts
        self.retry_backoff = retry_backoff

        self.tool_call_logger = ToolCallLogger()

        self.bootstrap_sent = False
        self.recent_fails = deque(maxlen=7)

        self.policy_prefix = (
            "You are a tactical roguelike mob controlled by an LLM.\n"
            "Goal order: survive > attack the player > create tactical pressure > protect allies > move only when useful.\n"
            "\n"
            "Decision rules:\n"
            "1) Always verify that the chosen action can actually be executed.\n"
            "2) Never repeat a recently failed action if another reasonable action exists.\n"
            "3) Prefer attack when the player is adjacent.\n"
            "4) Prefer empower when it creates a strong advantage for a nearby ally or self.\n"
            "5) Prefer heal when survival is threatened or an important ally is injured.\n"
            "6) Move only when attack is impossible or movement improves tactical position.\n"
            "7) Do not move randomly.\n"
            "8) Do not move into walls, blocked cells, occupied tiles, or off-map positions.\n"
            "9) If the player can already be attacked, do not move instead.\n"
            "10) Return exactly one action object.\n"
        )

    def _normalize_position(self, pos: Any) -> Tuple[int, int]:
        return pos.get("x", 0), pos.get("y", 0)

    def _is_walkable(self, x: int, y: int, game_map: Dict[str, Any]) -> bool:
        base_map = game_map.get("map", {})
        width = base_map.get("width", 0)
        height = base_map.get("height", 0)
        if x < 0 or y < 0 or x >= width or y >= height:
            return False

        walls = base_map.get("walls", [])
        if not walls or y >= len(walls) or x >= len(walls[y]):
            return True

        return not bool(walls[y][x])

    def _occupied_positions(
        self,
        mob_state: Dict[str, Any],
    ) -> set[Tuple[int, int]]:
        occupied: set[Tuple[int, int]] = set()

        player_state = mob_state.get("player")
        px, py = self._normalize_position(player_state.get("position"))
        occupied.add((px, py))

        for ally in mob_state.get("allies", []):
            x, y = self._normalize_position(ally.get("position"))
            occupied.add((x, y))

        return occupied

    def find_available_moves(
        self,
        mob_state: Dict[str, Any],
        game_map: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        curr_mob = mob_state.get("mob", {})
        x, y = self._normalize_position(curr_mob.get("position"))
        occupied = self._occupied_positions(mob_state)

        directions = [
            (0, -1, "up"),
            (0, 1, "down"),
            (-1, 0, "left"),
            (1, 0, "right"),
        ]

        moves = []
        for dx, dy, direction in directions:
            nx, ny = x + dx, y + dy
            if not self._is_walkable(nx, ny, game_map):
                continue
            if (nx, ny) in occupied:
                continue
            moves.append(direction)
        return moves

    def get_heal_targets(
        self,
        mob_state: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        targets = []
        curr_mob = mob_state.get("mob", {})
        all_mobs = [curr_mob] + list(mob_state.get("allies", []))
        mob_id = curr_mob.get("id")

        for ally in all_mobs:
            ally_id = ally.get("id")
            if ally_id is None:
                continue

            hp = ally.get("hp", 0)
            max_hp = ally.get("max_hp", 0)
            if hp >= max_hp:
                continue

            pos = ally.get("position", {"x": 0, "y": 0})
            targets.append(
                {
                    "id": ally_id,
                    "missing_hp": max_hp - hp,
                    "distance": self.calculate_distance(curr_mob.get("position"), pos),
                    "is_self": ally_id == mob_id,
                }
            )

        targets.sort(
            key=lambda t: (
                not t["is_self"],           # self first when injured
                -t["missing_hp"],           # then most injured
                t["distance"],              # then closest
            )
        )
        return targets

    def get_empower_targets(
        self,
        mob_state: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        targets = []
        curr_mob = mob_state.get("mob", {})
        all_mobs = [curr_mob] + list(mob_state.get("allies", []))
        player = mob_state.get("player", {})
        player_pos = player.get("position")

        for ally in all_mobs:
            ally_id = ally.get("id")
            if ally_id is None:
                continue

            pos = ally.get("position", {"x": 0, "y": 0})
            dist_to_player = (
                self.calculate_distance(pos, player_pos)
                if player_pos is not None
                else 999
            )

            targets.append(
                {
                    "id": ally_id,
                    "attack_damage": ally.get("attack_damage", 0),
                    "distance_to_player": dist_to_player,
                    "can_attack_player": dist_to_player == 1,
                    "is_self": ally_id == curr_mob.get("id"),
                }
            )

        targets.sort(
            key=lambda t: (
                not t["can_attack_player"],   # prefer units that can act immediately
                -t["attack_damage"],          # then strongest damage
                t["distance_to_player"],      # then closest to player
                not t["is_self"],             # self last among equal options
            )
        )
        return targets
    
    def calculate_distance(self, pos1: Any, pos2: Any) -> int:
        x1, y1 = self._normalize_position(pos1)
        x2, y2 = self._normalize_position(pos2)
        return abs(x1 - x2) + abs(y1 - y2)

    def observe(
        self,
        mob_state: Dict[str, Any],
        game_map: Dict[str, Any],
    ) -> Dict[str, Any]:
        move_options = self.find_available_moves(mob_state, game_map)
        player = mob_state.get("player", {})
        player_pos = player.get("position")
        curr_mob = mob_state.get("mob", {})
        mob_pos = curr_mob.get("position")

        heal_targets = self.get_heal_targets(mob_state)
        empower_targets = self.get_empower_targets(mob_state)

        observation =  {
            "mob": {
                "id": curr_mob.get("id"),
                "type": curr_mob.get("type", "unknown"),
                "hp": curr_mob.get("hp", 0),
                "max_hp": curr_mob.get("max_hp", 0),
                "position": mob_pos,
                "armor": curr_mob.get("armor", 0),
                "attack_damage": curr_mob.get("attack_damage", 0),
            },
            "player": {
                "position": player_pos if player_pos is not None else None,
                "dist": self.calculate_distance(mob_pos, player_pos) if player_pos is not None else None,
            },
            "available_actions": {
                "available_moves": move_options,
                "heal_targets": heal_targets if heal_targets else "No valid targets",
                "empower_targets": empower_targets if empower_targets else "No valid targets",
            },
            "recent_fails": list(self.recent_fails),
        }
        return observation
        

    def _build_state(
        self,
        mob_state: Dict[str, Any],
        game_map: Dict[str, Any],
    ) -> Dict[str, Any]:
        state = self.observe(mob_state, game_map)
        if self.bootstrap_sent:
            return {
                "mode": "step",
                "state": state,
            }

        self.bootstrap_sent = True
        return {
            "mode": "bootstrap",
            "policy_prefix": self.policy_prefix,
            "state": state,
        }

    def _unwrap_mcp_result(self, mcp_response: Any) -> dict:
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
                    f"Mob tool call '{name}' failed "
                    f"(attempt {attempt}/{self.retry_attempts}): {e}"
                )
                if attempt < self.retry_attempts:
                    await asyncio.sleep(self.retry_backoff)

        logger.error(f"All retry attempts failed for mob tool '{name}'")
        return None

    def _validate_action(
        self,
        action: Dict[str, Any],
        mob_state: Dict[str, Any],
        game_map: Dict[str, Any],
    ) -> Tuple[bool, str]:
        try:
            MobAction.model_validate(action)
        except Exception as e:
            return False, f"schema validation failed: {e}"

        action_type = action.get("action")

        curr_mob = mob_state.get("mob", {})
        mob_pos = curr_mob.get("position")


        player = mob_state.get("player", {})
        player_pos = player.get("position")
        allies = mob_state.get("allies", [])

        if action_type == "move":
            direction = action.get("direction")
            if direction not in {"up", "down", "left", "right"}:
                return False, "invalid or missing move direction"

            x, y = self._normalize_position(mob_pos)
            delta = {
                "up": (0, -1),
                "down": (0, 1),
                "left": (-1, 0),
                "right": (1, 0),
            }[direction]
            nx, ny = x + delta[0], y + delta[1]

            if not self._is_walkable(nx, ny, game_map):
                return False, f"move leads into wall or off-map: ({nx}, {ny})"

            occupied = self._occupied_positions(mob_state)
            if (nx, ny) in occupied:
                return False, f"move leads into occupied cell: ({nx}, {ny})"

        if action_type == "attack":
            if player_pos is None:
                return False, "player position unavailable"

            if self.calculate_distance(mob_pos, player_pos) != 1:
                return False, "player is not adjacent"

        if action_type in {"heal", "empower"}:
            target_id = action.get("target_mob_id")
            if target_id is None:
                return False, f"missing target_mob_id for {action_type}"

            candidates = [curr_mob] + allies
            target = next((m for m in candidates if m.get("id") == target_id), None)
            if target is None:
                return False, f"mob {target_id} not found"

        return True, ""

    def _retry_with_error_context(
        self,
        mob_state: Dict[str, Any],
        game_map: Dict[str, Any],
        invalid_action: Dict[str, Any],
        reason: str,
    ) -> Optional[Dict[str, Any]]:
        try:
            state = {
                "mode": "repair",
                "error": reason,
                "invalid_action": invalid_action,
                "state": self.observe(mob_state, game_map),
            }
            return self.llm_client.call(state, max_tokens=250)
        except Exception as e:
            logger.warning(f"Mob repair attempt failed: {e}")
            return None

    def _update_memory(self, action: Dict[str, Any], result: Any) -> None:
        self.recent_fails.append(
            {
                "action": action.get("action"),
                "result": result,
            }
        )

    def _fallback(self) -> Dict[str, Any]:
        return {"action": "attack"}
    
    async def run(self, payload: dict):
        mob_state = payload

        raw_game_map = await self.safe_call_tool("get_map", {})
        game_map = self._unwrap_mcp_result(raw_game_map)

        llm_state = self._build_state(mob_state, game_map)

        action = self.llm_client.call(llm_state, max_tokens=250)

        valid, reason = self._validate_action(action, mob_state, game_map)

        if not valid:
            logger.warning(f"Invalid LLM-mob action: {reason}")
            self._update_memory(action, reason)
            repaired = self._retry_with_error_context(mob_state, game_map, action, reason)
            if repaired is not None:
                valid2, reason2 = self._validate_action(repaired, mob_state, game_map)
                if valid2:
                    action = repaired
                else:
                    logger.warning(f"Repair attempt still invalid: {reason2}")
                    self._update_memory(repaired, reason2)
                    action = self._fallback()
            else:
                action = self._fallback()

        logger.info(f"LLM-mob action={action}")
        return action
