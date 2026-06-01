import os
import requests
from typing import Dict, Any
from state import Mob, Player, GameState


def llm_mob_action(mob: Mob, player: Player, state: GameState) -> Dict[str, Any]:
    # Заглушка: моб всегда атакует
    return {"action": "attack"}


# Раскомментировать, когда добавится llm


# AGENT_RUNNER_URL = os.getenv("AGENT_RUNNER_URL", "http://agent-runner:8002")

# def llm_mob_action(mob: Mob, player: Player, state: GameState) -> Dict[str, Any]:
#     """
#     Отправляет запрос к сервису agent-runner и возвращает действие для LLM-моба.
#     Ожидаемый ответ может содержать:
#         - {"action": "attack"}
#         - {"action": "move", "new_position": [x, y]}
#         - {"action": "heal", "target_mob_id": X}
#         - {"action": "empower", "target_mob_id": X}
#     """
#     payload = {
#         "mob": {
#             "id": mob.id,
#             "type": mob.type,
#             "hp": mob.hp,
#             "max_hp": mob.max_hp,
#             "position": mob.position,
#             "armor": mob.armor,
#         },
#         "player": {
#             "hp": player.hp,
#             "max_hp": player.max_hp,
#             "position": player.position,
#             "armor": player.armor,
#             "fury": player.fury,
#             "sin": player.sin,
#         },
#         "allies": [
#             {
#                 "id": m.id,
#                 "type": m.type,
#                 "hp": m.hp,
#                 "position": m.position,
#             }
#             for m in state.mobs.values() if m.id != mob.id
#         ],
#         "turn": state.turn_count,
#     }
#
#     try:
#         response = requests.post(
#             f"{AGENT_RUNNER_URL}/mob-decide",
#             json=payload,
#             timeout=0.1,
#         )
#         response.raise_for_status()
#         action = response.json()
#         if "action" not in action:
#             raise ValueError("No 'action' field in response")
#         return action
#     except Exception as e:
#         print(f"[LLM Mob] Request failed: {e}, falling back to attack")
#         return {"action": "attack"}