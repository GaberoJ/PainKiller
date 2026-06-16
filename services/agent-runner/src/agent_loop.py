import asyncio
import logging
import json
from collections import deque
from dataclasses import dataclass
from typing import List, Dict, Any, Optional, Tuple

from logger import ToolCallLogger

logger = logging.getLogger(__name__)


@dataclass
class GameStats:
    steps: int = 0
    tokens_used: int = 0
    victory: bool = False
    final_hp: int = 0
    final_sin: int = 0
    final_turn: int = 0
    tool_calls: int = 0
    errors: int = 0


class AgentLoop:
    def __init__(
        self,
        mcp_client,
        llm_client,
        max_steps,
        max_tokens,
        retry_attempts,
        retry_backoff,
    ):
        self.mcp_client = mcp_client
        self.llm_client = llm_client

        self.max_steps = max_steps
        self.max_tokens = max_tokens

        self.retry_attempts = retry_attempts
        self.retry_backoff = retry_backoff

        self.stats = GameStats()
        self.tool_call_logger = ToolCallLogger()

        self.recent_fails = deque(maxlen=7)

        self.bootstrap_sent = False

        self.policy_prefix = (
            "You are a tactical roguelike player.\n"
            "Goal order: survive > defeat enemies > use strong skills effectively > preserve resources.\n"
            "After all enemies are defeated, immediately travel to the exit to enter the next level.\n"
            "\n"
            "Decision rules:\n"
            "1) Always verify that the chosen action can actually be executed.\n"
            "2) Never repeat a recently failed action if another reasonable action exists.\n"
            "3) Evaluate ready skills before basic attacks and before movement.\n"
            "4) If a READY skill can hit an enemy, kill an enemy, hit multiple enemies, or create a strong tactical advantage, "
            "prefer use_skill over attack_mob and over move_player.\n"
            "5) If no skill is clearly valuable, then prefer attack_mob when an enemy is adjacent.\n"
            "6) Move if it improves position, closes distance, escapes danger, or enables a better future action.\n"
            "7) Do not move if a strong skill can solve the turn without movement.\n"
            "8) Use an item only when it has immediate tactical value.\n"
            "9) Defend only if threatened and no better proactive action exists.\n"
            "10) Skip turn only as a last resort.\n"
            "\n"
            "Anti-loop rules:\n"
            "- Do not repeat a move that recently failed.\n"
            "- Do not oscillate between the same cells.\n"
            "- If a plan is not working, try a different approach.\n"
            "\n"
            "Return exactly one action object."
        )

    async def safe_call_tool(self, name, arguments):
        for attempt in range(1, self.retry_attempts + 1):
            try:
                raw_result = await self.mcp_client.call_tool(
                    name,
                    arguments
                )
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

        logger.error(
            f"All retry attempts failed for tool '{name}'. "
            f"Skipping turn."
        )

        return None
    
    def _normalize_position(self, pos: Any) -> Tuple[int, int]:
        return pos.get("x", 0), pos.get("y", 0)
    
    def _occupied_positions(self, player_state: dict, game_map: dict) -> set[Tuple[int, int]]:
        occupied: set[Tuple[int, int]] = set()

        pos = player_state.get("position", {"x": 0, "y": 0})
        x, y = self._normalize_position(pos)
        occupied.add((x, y))

        for mob in game_map.get("mobs", []):
            mpos = mob.get("position")
            mx, my = self._normalize_position(mpos)
            occupied.add((mx, my))
        return occupied
    
    def _get_available_directions(self, player_state: dict, game_map: dict) -> list:
        pos = player_state.get("position", {"x": 0, "y": 0})
        x, y = self._normalize_position(pos)

        directions = {
            "up": (x, y - 1),
            "down": (x, y + 1),
            "left": (x - 1, y),
            "right": (x + 1, y),
        }
        
        available = []
        occupied = self._occupied_positions(player_state, game_map)
        for direction, (new_x, new_y) in directions.items():
            if self._is_walkable(new_x, new_y, game_map) and not (new_x, new_y) in occupied:
                available.append(direction)
        return available
    
    def _get_affected_positions(self, center: Tuple[int, int], pattern: str, width: int = 20, height: int = 20) -> List[Tuple[int, int]]:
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
    
    def _get_skill_targets(self, pos: dict, skill: dict, mobs: list[dict], game_map) -> dict:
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
            for mob in mobs:
                mpos = (mob["position"]["x"], mob["position"]["y"])
                if mpos in affected:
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

    def observe(self, player_state: dict, game_map: dict) -> dict:
        p_pos = player_state.get("position", {"x": 0, "y": 0})
        px, py = self._normalize_position(p_pos)

        mobs = []
        for mob in game_map.get("mobs", []):
            mpos = mob.get("position", {"x": 0, "y": 0})
            mx, my = self._normalize_position(mpos)
            mobs.append({
                "id": mob.get("id"),
                "position": mpos,
                "hp": mob.get("hp"),
                "armor": mob.get("armor"),
                "dist": abs(mx - px) + abs(my - py),
            })
        mobs.sort(key=lambda m: m["dist"])

        items = []
        for item in game_map.get("items", []):
            ipos = item.get("position", {"x": 0, "y": 0})
            ix, iy = self._normalize_position(ipos)
            items.append({
                "id": item.get("id"),
                "type": item.get("type"),
                "position": ipos,
                "dist": abs(ix - px) + abs(iy - py),
            })
        items.sort(key=lambda i: i["dist"])

        inventory = [
            {
                "id": it.get("id"),
                "type": it.get("type"),
                "value": it.get("value"),
            }
            for it in player_state.get("inventory", [])
        ]

        available_directions = self._get_available_directions(player_state, game_map)

        skills = []
        for s in player_state.get("skills", []):
            best_target = self._get_skill_targets(p_pos, s, mobs, game_map)
            skills.append({
                "id": s.get("id"),
                "fury_cost": s.get("fury_cost"),
                "ready": s.get("current_cooldown", 0) == 0,
                "best_target": best_target if best_target else f"No valid targets",
            })

        observation = {
            "player": {
                "hp": player_state.get("hp", 0),
                "max_hp": player_state.get("max_hp", 0),
                "armor": player_state.get("armor", 0),
                "fury": player_state.get("fury", 0),
                "max_fury": player_state.get("max_fury", 0),
                "sin": player_state.get("sin", 0),
                "position": p_pos,
            },
            "inventory": inventory,
            "skills": skills,
            "available_directions": available_directions,
            "visible_mobs": mobs,
            "visible_items": items,
            "recent_fails": list(self.recent_fails),
        }
        return observation
    
    def next_room(self, player_state: dict, game_map: dict) -> dict:
        doors = game_map["map"]["doors"]
        exit_positions = [door["position"] for door in doors]

        p_pos = player_state.get("position", {"x": 0, "y": 0})

        available_directions = self._get_available_directions(player_state, game_map)

        state = {
            "exit_positions": exit_positions,
            "player_position": p_pos,
            "available_directions": available_directions,
            "recent_fails": list(self.recent_fails),
        }
        return state

    def _build_state(self, player_state: dict, game_map: dict) -> dict:
        if self.stats.victory:
            return {
                "mode": "next_room",
                "state": self.next_room(player_state, game_map),
            }
        if self.bootstrap_sent:
            return {
                "mode": "step",
                "state": self.observe(player_state, game_map),
            }
        self.bootstrap_sent=True
        return {
            "mode": "bootstrap",
            "policy_prefix": self.policy_prefix,
            "state": self.observe(player_state, game_map),
        }
    
    def _is_walkable(self, x: int, y: int, game_map: dict) -> bool:
        game_map = game_map.get("map")
        width = game_map.get("width", 0)
        height = game_map.get("height", 0)
        if x < 0 or y < 0 or x >= width or y >= height:
            return False

        walls = game_map.get("walls", [])
        doors = game_map.get("doors", [])
        
        for door in doors:
            dx, dy = self._normalize_position(door.get("position", {}))
            if dx == x and dy == y and door.get("is_open", False):
                return True

        return not bool(walls[y][x])
    
    def _adjacent(self, a: dict, b: dict) -> bool:
        ax, ay = self._normalize_position(a)
        bx, by = self._normalize_position(b)
        return abs(ax - bx) + abs(ay - by) == 1

    def _validate_action(
        self,
        action: Dict[str, Any],
        player_state: dict,
        game_map: dict,
    ) -> tuple[bool, str]:
        """
        This checks whether the selected action is legal in the current game state.
        """
        action_type = action.get("action")

        pos = player_state.get("position", {"x": 0, "y": 0})
        px, py = self._normalize_position(pos)

        if action_type == "move_player":
            direction = action.get("direction")
            available_directions = self._get_available_directions(player_state, game_map)
            if direction not in available_directions:
                return False, "invalid move direction"

        elif action_type == "attack_mob":
            mob_id = action.get("mob_id")
            if mob_id is None:
                return False, "missing mob_id"
            mob = next((m for m in game_map.get("mobs", []) if m.get("id") == mob_id), None)
            if not mob:
                return False, "unknown mob_id"
            mpos = mob.get("position", {"x": 0, "y": 0})
            if not self._adjacent(pos, mpos):
                return False, "target is not adjacent"

        elif action_type == "use_skill":
            skill_id = action.get("skill_id")
            tx = action.get("target_x")
            ty = action.get("target_y")
            if skill_id is None:
                return False, "missing skill_id"
            if tx is None or ty is None:
                return False, "missing target coordinates"

            skill = next((s for s in player_state.get("skills", []) if s.get("id") == skill_id), None)
            if not skill:
                return False, "unknown skill_id"
            if skill.get("current_cooldown", 0) != 0:
                return False, "skill not ready"
            if skill.get("fury_cost", 0) > player_state.get("fury", 0):
                return False, "not enough fury"

            if tx != -1 and ty != -1:
                map = game_map.get("map")
                width = map.get("width", 0)
                height = map.get("height", 0)
                if tx < 0 or ty < 0 or tx >= width or ty >= height:
                    return False, "target coordinates out of bounds"
                
            skill_range = skill.get("range", 1)
            if skill_range > 0:
                dist = abs(tx - px) + abs(ty - py)
                if dist > skill_range:
                    return False, f"target too far, distance is {dist} but skill range is {skill_range}"
                
            if not self._has_line_of_sight(pos, tx, ty, game_map):
                return False, "no line of sight to target"

        elif action_type == "use_item":
            item_id = action.get("item_id")
            if item_id is None:
                return False, "missing item_id"
            item = next((it for it in player_state.get("inventory", []) if it.get("id") == item_id), None)
            if not item:
                return False, "item not in inventory"
            
        elif action_type == "skip_turn":
            hp = player_state.get("hp", 0)
            max_hp = player_state.get("max_hp", 0)
            if self.stats.victory and hp == max_hp:
                return False, "all enemies are defeated, move toward the exit"

        elif action_type in {"defend", "skip_turn", "end_turn"}:
            pass
        else:
            return False, f"unknown action type: {action_type}"

        return True, ""

    def _retry_with_error_context(
        self,
        player_state: dict,
        game_map: dict,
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
                "state": self.observe(player_state, game_map),
            }
            repaired = self.llm_client.call(state, max_tokens=250)
            return repaired
        except Exception as e:
            logger.warning(f"Repair attempt failed: {e}")
            return None
        
    def _update_memory(
        self,
        action: Dict[str, Any],
        result: Any,
    ) -> None:
        action = action.get("action")
        entry = {
            "action": action,
            "result": result,
        }
        self.recent_fails.append(entry)
    
    def _get_fallback(self, player_state: dict) -> dict:
        """Calculate a safe action without LLM if it fails"""
        current_hp = player_state.get("hp", 100)
        max_hp = player_state.get("max_hp", 100)
        
        if (current_hp / max_hp) < 0.3:
            return {"action": "defend"}
            
        return {"action": "skip_turn"}
        
    def _unwrap_mcp_result(self, mcp_response: Any) -> dict:
        """Unwrap standard MCP tool tool_call response content"""
        if not mcp_response or not isinstance(mcp_response, dict):
            return {}
        
        if "content" in mcp_response and isinstance(mcp_response["content"], list):
            for block in mcp_response["content"]:
                if block.get("type") == "text":
                    try:
                        return json.loads(block.get("text", "{}"))
                    except json.JSONDecodeError:
                        logger.error(f"Failed to parse inner text as JSON: {block.get('text')}")
                        return {}
        
        return mcp_response

    async def _execute_action(self, action: dict) -> dict:
        """Execute action through MCP tools"""
        
        action_type = action.get("action")
        
        if action_type == "move_player":
            return await self.safe_call_tool("move_player", {
                "direction": action.get("direction", "up")
            })
        
        elif action_type == "attack_mob":
            return await self.safe_call_tool("attack_mob", {
                "mob_id": action.get("mob_id", 1)
            })
        
        elif action_type == "defend":
            return await self.safe_call_tool("defend", {})
        
        elif action_type == "skip_turn":
            return await self.safe_call_tool("skip_turn", {})
        
        elif action_type == "end_turn":
            return await self.safe_call_tool("end_turn", {})
        
        elif action_type == "use_skill":
            return await self.safe_call_tool("use_skill", {
                "skill_id": action.get("skill_id", 1),
                "target_x": action.get("target_x", 0),
                "target_y": action.get("target_y", 0)
            })
        
        elif action_type == "use_item":
            return await self.safe_call_tool("use_item", {
                "item_id": action.get("item_id", 1)
            })
        
        else:
            raise ValueError(f"Unknown action: {action_type}")

    def _estimate_tokens(self, text: str) -> int:
        """Estimate tokens (1 word ≈ 1.3 tokens)"""
        return max(1, int(len(text.split()) * 1.3))

    async def run(self) -> GameStats:
        """Run one game from start to finish"""
        
        logger.info("Starting game...")
        self.stats = GameStats()
        self.bootstrap_sent = False
        self.recent_fails.clear()
        
        try:           
            while (
                self.stats.steps < self.max_steps
                and self.stats.tokens_used < self.max_tokens
            ):
                raw_player_state = await self.safe_call_tool("get_player_state", {})
                player_state = self._unwrap_mcp_result(raw_player_state)
                
                if not player_state:
                    self.stats.steps += 1
                    self.stats.errors += 1
                    continue

                if player_state.get("hp", 0) <= 0:
                    logger.info("Player died")
                    self.stats.victory = False
                    self.stats.final_hp = 0
                    break

                raw_game_map = await self.safe_call_tool("get_map", {})
                game_map = self._unwrap_mcp_result(raw_game_map)

                if not game_map:
                    self.stats.steps += 1
                    self.stats.errors += 1
                    continue
                
                mobs = game_map.get("mobs", [])
                if not mobs:
                    logger.info("All mobs defeated - the room is cleared!")
                    self.stats.victory = True
                else:
                    self.stats.victory = False

                llm_state = self._build_state(player_state, game_map)
                tokens_used = 0
                try:
                    if player_state.get("ap") <= 0:
                        action = {"action": "end_turn"}
                    else:
                        action = self.llm_client.call(llm_state, max_tokens=500)
                        tokens_used = self._estimate_tokens(json.dumps(llm_state, ensure_ascii=False) + json.dumps(action, ensure_ascii=False))

                except Exception as e:
                    logger.warning(f"LLM error: {e}. Switching to smart fallback.")
                    self.stats.errors += 1
                    action = self._get_fallback(player_state)

                valid, reason = self._validate_action(action, player_state, game_map)
                if not valid:
                    logger.warning(f"Invalid LLM action: {reason}")
                    repaired = self._retry_with_error_context(player_state, game_map, action, reason)
                    if repaired is not None:
                        valid2, reason2 = self._validate_action(repaired, player_state, game_map)
                        if valid2:
                            action = repaired
                        else:
                            logger.warning(f"Repair attempt still invalid: {reason2}")
                            self._update_memory(repaired, reason2)
                            action = self._get_fallback(player_state)
                    else:
                        action = self._get_fallback(player_state)

                try:
                    result = await self._execute_action(action)
                    
                    logger.info(
                        f"[STEP {self.stats.steps + 1}] "
                        f"action={action.get('action')} "
                        f"result={result}"
                    )

                except Exception as e:
                    logger.warning(f"Action execution error: {e}")
                    self.stats.errors += 1

                self.stats.steps += 1
                self.stats.tokens_used += tokens_used
                self.stats.tool_calls += 1
                self.stats.final_hp = player_state.get("hp", 0)
                self.stats.final_sin = player_state.get("sin", 0)\

            if self.stats.steps >= self.max_steps:
                logger.warning(f"Max steps exceeded ({self.max_steps})")
                self.stats.victory = False

            if self.stats.tokens_used >= self.max_tokens:
                logger.warning(f"Max tokens exceeded ({self.max_tokens})")
                self.stats.victory = False

        except Exception as e:
            logger.error(f"Unexpected error in game loop: {e}", exc_info=True)
            self.stats.errors += 1

        logger.info(
            f"Game ended: Victory={self.stats.victory}, "
            f"Steps={self.stats.steps}, Tokens={self.stats.tokens_used}, "
            f"Final HP={self.stats.final_hp}, Final Sin={self.stats.final_sin},"
            f"Errors={self.stats.errors}"
        )

        return self.stats