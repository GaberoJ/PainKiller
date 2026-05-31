from typing import Dict, Any
from state import Mob, Player, GameState

def llm_mob_action(mob: Mob, player: Player, state: GameState) -> Dict[str, Any]:
    """Заглушка для LLM-моба. Будет заменена вызовом LLM позже."""
    return {"type": "attack"}