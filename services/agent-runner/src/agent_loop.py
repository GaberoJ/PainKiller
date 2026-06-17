import logging
import json
from collections import deque
from dataclasses import dataclass
from typing import Dict, Any

from utils import Utils

logger = logging.getLogger(__name__)


@dataclass
class GameStats:
    steps: int = 0
    tokens_used: int = 0
    victory: bool = False
    final_hp: int = 0
    final_sin: int = 0
    rooms_cleared: int = 0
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
        self.llm_client = llm_client

        self.max_steps = max_steps
        self.max_tokens = max_tokens

        self.room_cleared = False

        self.stats = GameStats()

        self.utils = Utils(
            mcp_client,
            llm_client,
            retry_attempts,
            retry_backoff,
        )

        self.recent_fails = deque(maxlen=7)

    
    def _get_available_directions(self, player_state: dict, game_map: dict) -> list:
        return self.utils._get_available_directions(
            player_state=player_state, 
            mobs=game_map.get("mobs", []), 
            pos=player_state.get("position", {"x": 0, "y": 0}),
            game_map=game_map)

    def observe(self, player_state: dict, game_map: dict) -> dict:
        p_pos = player_state.get("position", {"x": 0, "y": 0})
        px, py = self.utils._normalize_position(p_pos)

        mobs = []
        map_mobs = game_map.get("mobs", [])
        for mob in map_mobs:
            mpos = mob.get("position", {"x": 0, "y": 0})
            mx, my = self.utils._normalize_position(mpos)
            
            mob_id = mob.get("id")
            if mob_id == 99 and len(map_mobs) > 1:
                continue

            mobs.append({
                "id": mob_id,
                "position": mpos,
                "hp": mob.get("hp"),
                "armor": mob.get("armor"),
                "dist": abs(mx - px) + abs(my - py),
            })
        mobs.sort(key=lambda m: m["dist"])

        items = []
        for item in game_map.get("items", []):
            ipos = item.get("position", {"x": 0, "y": 0})
            ix, iy = self.utils._normalize_position(ipos)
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
            best_target = self.utils._get_skill_targets(p_pos, s, mobs, game_map)
            if (s.get("current_cooldown", 0) == 0) and (player_state.get("fury", 0) >= s.get("fury_cost", 0)):
                skills.append({
                    "id": s.get("id"),
                    "best_target": best_target if best_target else f"No valid targets",
                })

        observation = {
            "player": {
                "hp": player_state.get("hp", 0),
                "max_hp": player_state.get("max_hp", 0),
                "armor": player_state.get("armor", 0),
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
        right_door = next((d for d in doors if d.get("name") == 'right_door'), None)

        if not right_door:
            self.stats.victory = True
            return {}

        p_pos = player_state.get("position", {"x": 0, "y": 0})
        d_pos = right_door["position"]

        available_directions = self._get_available_directions(player_state, game_map)

        state = {
            "exit_position": d_pos,
            "player_position": p_pos,
            "available_directions": available_directions,
            "distance": self.utils.calculate_distance(p_pos, d_pos),
            "recent_fails": list(self.recent_fails),
        }
        logger.info(state)
        return state

    def _build_state(self, player_state: dict, game_map: dict) -> dict:
        if self.room_cleared:
            return self.next_room(player_state, game_map),
        return self.observe(player_state, game_map)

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
        px, py = self.utils._normalize_position(pos)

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
            if not self.utils._adjacent(pos, mpos):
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
                
            if not self.utils._has_line_of_sight(pos, tx, ty, game_map):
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
            if self.room_cleared and hp == max_hp:
                return False, "all enemies are defeated, move toward the exit"

        elif action_type in {"defend", "skip_turn", "end_turn"}:
            pass
        else:
            return False, f"unknown action type: {action_type}"

        return True, ""
        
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

    async def _execute_action(self, action: dict) -> dict:
        """Execute action through MCP tools"""
        
        action_type = action.get("action")
        
        if action_type == "move_player":
            return await self.utils.safe_call_tool("move_player", {
                "direction": action.get("direction", "up")
            })
        
        elif action_type == "attack_mob":
            return await self.utils.safe_call_tool("attack_mob", {
                "mob_id": action.get("mob_id", 1)
            })
        
        elif action_type == "defend":
            return await self.utils.safe_call_tool("defend", {})
        
        elif action_type == "skip_turn":
            return await self.utils.safe_call_tool("skip_turn", {})
        
        elif action_type == "end_turn":
            return await self.utils.safe_call_tool("end_turn", {})
        
        elif action_type == "use_skill":
            return await self.utils.safe_call_tool("use_skill", {
                "skill_id": action.get("skill_id", 1),
                "target_x": action.get("target_x", 0),
                "target_y": action.get("target_y", 0)
            })
        
        elif action_type == "use_item":
            return await self.utils.safe_call_tool("use_item", {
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
        self.recent_fails.clear()
        
        try:           
            while (
                self.stats.steps < self.max_steps
                and self.stats.tokens_used < self.max_tokens
            ):
                raw_player_state = await self.utils.safe_call_tool("get_player_state", {})
                player_state = self.utils._unwrap_mcp_result(raw_player_state)
                
                if not player_state:
                    self.stats.steps += 1
                    self.stats.errors += 1
                    continue

                if player_state.get("hp", 0) <= 0:
                    logger.info("Player died")
                    self.stats.victory = False
                    self.stats.final_hp = 0
                    break

                raw_game_map = await self.utils.safe_call_tool("get_map", {})
                game_map = self.utils._unwrap_mcp_result(raw_game_map)

                if not game_map:
                    self.stats.steps += 1
                    self.stats.errors += 1
                    continue
                
                mobs = game_map.get("mobs", [])
                if not mobs:
                    if not self.room_cleared:
                        logger.info("All mobs defeated - room cleared!")
                        self.room_cleared = True
                        self.stats.rooms_cleared += 1
                else:
                    self.room_cleared = False

                llm_state = self._build_state(player_state, game_map)
                tokens_used = 0

                if self.stats.victory:
                    logger.info("All rooms cleared - VICTORY!")
                    break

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
                self._update_memory(action, reason)
                if not valid:
                    logger.warning(f"Invalid LLM action: {reason}")
                    repaired = self.utils._retry_with_error_context(llm_state, action, reason)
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
                    result_error = result.get("error", {})
                    if result_error:
                        self._update_memory(action, result_error)
                    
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
            f"Final HP={self.stats.final_hp}, Final Sin={self.stats.final_sin},"
            f"Rooms cleared={self.stats.rooms_cleared},"
            f"Steps={self.stats.steps}, Tokens={self.stats.tokens_used}, "
            f"Errors={self.stats.errors}"
        )

        return self.stats