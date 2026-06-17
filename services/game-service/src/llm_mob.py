import os
import requests
import logging
from typing import Dict, Any
from state import Mob, Player, GameState

logger = logging.getLogger(__name__)

AGENT_RUNNER_URL = os.getenv("AGENT_RUNNER_URL", "http://agent-runner:8002")


def llm_mob_action(mob: Mob, player: Player, game_state: GameState) -> Dict[str, Any]:
    payload = {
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
                "attack_damage": ally.attack_damage
            }
            for ally in game_state.mobs.values() if ally.id != mob.id
        ],
        "turn": game_state.turn_count,
        "game_over": game_state.game_over
    }

    try:
        response = requests.post(
            f"{AGENT_RUNNER_URL}/mob-decide",
            json=payload,
            timeout=10.0
        )
        response.raise_for_status()
        action = response.json()

        if "action" not in action:
            raise ValueError("No action field")

        return action

    except Exception as e:
        logger.warning(f"LLM mob {mob.id} error: {e}, falling back to attack")
        return {"action": "attack"}