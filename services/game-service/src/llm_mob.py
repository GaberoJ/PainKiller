import os
import requests
import logging
from typing import Dict, Any, List, Tuple, Optional
from state import Mob, Player, GameState

logger = logging.getLogger(__name__)

AGENT_RUNNER_URL = os.getenv("AGENT_RUNNER_URL", "http://agent-runner:8002")


def calculate_distance(pos1: Tuple[int, int], pos2: Tuple[int, int]) -> int:
    return abs(pos1[0] - pos2[0]) + abs(pos1[1] - pos2[1])


def find_adjacent_positions(position: Tuple[int, int], game_state: GameState) -> List[Dict[str, int]]:
    x, y = position
    directions = [
        (0, -1, "up"), (0, 1, "down"),
        (-1, 0, "left"), (1, 0, "right")
    ]
    adjacent = []
    for dx, dy, dir_name in directions:
        nx, ny = x + dx, y + dy
        if game_state.map.is_walkable(nx, ny) and not game_state.get_mob_at(nx, ny):
            adjacent.append({"x": nx, "y": ny, "direction": dir_name})
    return adjacent


def get_heal_targets(mob: Mob, game_state: GameState) -> List[Dict[str, Any]]:
    targets = []
    for ally in game_state.mobs.values():
        if ally.id != mob.id and ally.hp < ally.max_hp:
            distance = calculate_distance(mob.position, ally.position)
            targets.append({
                "id": ally.id,
                "type": ally.type,
                "hp": ally.hp,
                "max_hp": ally.max_hp,
                "missing_hp": ally.max_hp - ally.hp,
                "distance": distance,
                "can_heal": True
            })
    return sorted(targets, key=lambda t: t["missing_hp"], reverse=True)


def get_empower_targets(mob: Mob, player: Player, game_state: GameState) -> List[Dict[str, Any]]:
    targets = []
    for ally in game_state.mobs.values():
        if ally.id != mob.id:
            distance_to_player = calculate_distance(ally.position, player.position)
            targets.append({
                "id": ally.id,
                "type": ally.type,
                "damage": ally.attack_damage,
                "distance_to_player": distance_to_player,
                "can_attack": distance_to_player == 1,
                "position": {"x": ally.position[0], "y": ally.position[1]}
            })
    return sorted(targets, key=lambda t: t["damage"], reverse=True)


def validate_llm_action(
        action: Dict[str, Any],
        mob: Mob,
        player: Player,
        game_state: GameState
) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    action_type = action.get("action")

    if action_type == "attack":
        distance = calculate_distance(mob.position, player.position)
        if distance == 1:
            return True, "", action
        else:
            adjacent = find_adjacent_positions(mob.position, game_state)
            if adjacent:
                return True, "", {"action": "move", "new_position": adjacent[0]}
            return False, f"Cannot attack - too far (distance {distance}) and no move options", None

    elif action_type == "move":
        new_pos = action.get("new_position")
        if not new_pos:
            return False, "Missing new_position", None

        if isinstance(new_pos, list):
            new_pos = {"x": new_pos[0], "y": new_pos[1]}

        x, y = new_pos.get("x"), new_pos.get("y")
        if x is None or y is None:
            return False, "Invalid new_position format", None

        if not game_state.map.is_walkable(x, y):
            return False, f"Position ({x}, {y}) is not walkable", None

        if game_state.get_mob_at(x, y):
            return False, f"Position ({x}, {y}) is occupied by another mob", None

        distance = calculate_distance(mob.position, (x, y))
        if distance != 1:
            return False, f"Can only move to adjacent cells (distance {distance})", None

        return True, "", {"action": "move", "new_position": {"x": x, "y": y}}

    elif action_type == "heal":
        target_id = action.get("target_mob_id")
        if not target_id:
            return False, "Missing target_mob_id", None

        target = game_state.mobs.get(target_id)
        if not target:
            return False, f"Mob {target_id} not found", None

        if target.id == mob.id:
            return False, "Cannot heal self", None

        if target.hp >= target.max_hp:
            return False, f"Target {target_id} already at full HP", None

        return True, "", {"action": "heal", "target_mob_id": target_id}

    elif action_type == "empower":
        target_id = action.get("target_mob_id")
        if not target_id:
            return False, "Missing target_mob_id", None

        target = game_state.mobs.get(target_id)
        if not target:
            return False, f"Mob {target_id} not found", None

        if target.id == mob.id:
            return False, "Cannot empower self", None

        distance_to_player = calculate_distance(target.position, player.position)
        if distance_to_player != 1:
            return False, f"Target cannot attack player (distance {distance_to_player})", None

        return True, "", {"action": "empower", "target_mob_id": target_id}

    else:
        return False, f"Unknown action type: {action_type}", None


def build_llm_payload(mob: Mob, player: Player, game_state: GameState) -> Dict[str, Any]:
    adjacent_positions = find_adjacent_positions(mob.position, game_state)
    can_attack = calculate_distance(mob.position, player.position) == 1
    can_heal = len(get_heal_targets(mob, game_state)) > 0
    can_empower = len(get_empower_targets(mob, player, game_state)) > 0

    return {
        "mob": {
            "id": mob.id,
            "type": mob.type,
            "hp": mob.hp,
            "max_hp": mob.max_hp,
            "position": {"x": mob.position[0], "y": mob.position[1]},
            "armor": mob.armor,
            "attack_damage": mob.attack_damage,
            "ap": mob.ap,
            "max_ap": mob.max_ap
        },
        "player": {
            "hp": player.hp,
            "max_hp": player.max_hp,
            "position": {"x": player.position[0], "y": player.position[1]},
            "armor": player.armor,
            "fury": player.fury,
            "sin": player.sin
        },
        "allies": [
            {
                "id": ally.id,
                "type": ally.type,
                "hp": ally.hp,
                "max_hp": ally.max_hp,
                "position": {"x": ally.position[0], "y": ally.position[1]},
                "attack_damage": ally.attack_damage,
                "distance_to_player": calculate_distance(ally.position, player.position)
            }
            for ally in game_state.mobs.values() if ally.id != mob.id
        ],
        "available_actions": {
            "can_attack": can_attack,
            "can_move": len(adjacent_positions) > 0,
            "available_moves": adjacent_positions,
            "can_heal": can_heal,
            "heal_targets": get_heal_targets(mob, game_state),
            "can_empower": can_empower,
            "empower_targets": get_empower_targets(mob, player, game_state)
        },
        "turn": game_state.turn_count,
        "game_over": game_state.game_over
    }


def llm_mob_action(mob: Mob, player: Player, game_state: GameState) -> Dict[str, Any]:
    if not AGENT_RUNNER_URL:
        logger.warning("AGENT_RUNNER_URL not set, falling back to attack")
        return {"action": "attack"}

    payload = build_llm_payload(mob, player, game_state)

    try:
        response = requests.post(
            f"{AGENT_RUNNER_URL}/mob-decide",
            json=payload,
            timeout=0.5
        )
        response.raise_for_status()
        action = response.json()

        is_valid, error, corrected_action = validate_llm_action(action, mob, player, game_state)

        if is_valid:
            return corrected_action or action
        else:
            logger.warning(f"LLM mob {mob.id} invalid action: {error}, falling back to attack")
            return {"action": "attack"}

    except requests.exceptions.Timeout:
        logger.warning(f"LLM mob {mob.id} request timeout, falling back to attack")
        return {"action": "attack"}
    except requests.exceptions.ConnectionError:
        logger.warning(f"LLM mob {mob.id} connection error to {AGENT_RUNNER_URL}, falling back to attack")
        return {"action": "attack"}
    except Exception as e:
        logger.error(f"LLM mob {mob.id} error: {e}, falling back to attack")
        return {"action": "attack"}