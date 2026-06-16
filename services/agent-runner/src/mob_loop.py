import asyncio
import json
import logging
from collections import deque
from typing import Any, Dict, List, Optional, Tuple

from game_action import MobAction
from llm_client import LLMProvider
from utils import Utils

logger = logging.getLogger(__name__)

class MobLoop:
    def __init__(
        self,
        mcp_client,
        llm_client: LLMProvider,
        retry_attempts: int = 2,
        retry_backoff: float = 1.0,
    ):
        self.llm_client = llm_client

        self.utils = Utils(
            mcp_client,
            llm_client,
            retry_attempts,
            retry_backoff,
        )

        self.recent_fails = deque(maxlen=7)

    def find_available_moves(self, mob_state: Dict[str, Any], game_map: Dict[str, Any]) -> List[Dict[str, Any]]:
        curr_mob = mob_state.get("mob", {})
        return self.utils._get_available_directions(
            player_state=mob_state.get("player", {}),
            mobs=mob_state.get("allies", []),
            pos=curr_mob.get("position"),
            game_map=game_map)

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
                    "distance": self.utils.calculate_distance(curr_mob.get("position"), pos),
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
                self.utils.calculate_distance(pos, player_pos)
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
                "dist": self.utils.calculate_distance(mob_pos, player_pos) if player_pos is not None else None,
            },
            "available_actions": {
                "available_moves": move_options,
                "heal_targets": heal_targets if heal_targets else "No valid targets",
                "empower_targets": empower_targets if empower_targets else "No valid targets",
            },
            "recent_fails": list(self.recent_fails),
        }
        return observation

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
            available_directions = self.find_available_moves(mob_state, game_map)
            if direction not in available_directions:
                return False, "invalid move direction"

        if action_type == "attack":
            if player_pos is None:
                return False, "player position unavailable"

            if not self.utils._adjacent(mob_pos, player_pos):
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

        raw_game_map = await self.utils.safe_call_tool("get_map", {})
        game_map = self.utils._unwrap_mcp_result(raw_game_map)

        llm_state = self.observe(mob_state, game_map)

        action = self.llm_client.call(llm_state, max_tokens=250)

        valid, reason = self._validate_action(action, mob_state, game_map)

        if not valid:
            logger.warning(f"Invalid LLM-mob action: {reason}")
            self._update_memory(action, reason)
            repaired = self.utils._retry_with_error_context(llm_state, action, reason)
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
