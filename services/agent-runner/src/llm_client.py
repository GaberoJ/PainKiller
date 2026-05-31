import random
import logging

logger = logging.getLogger(__name__)

DIRECTIONS = ["up", "down", "left", "right"]


class BaseLLMClient:
    def choose_action(self, state, game_map):
        raise NotImplementedError


class DummyLLMClient(BaseLLMClient):
    def choose_action(self, state, game_map):
        actions = []

        actions.append({
            "tool": "move_player",
            "arguments": {
                "direction": random.choice(DIRECTIONS)
            }
        })

        mobs = game_map.get("mobs", [])
        if mobs:
            actions.append({
                "tool": "attack_mob",
                "arguments": {
                    "mob_id": mobs[0]["id"]
                }
            })

        items = game_map.get("items", [])
        if items:
            actions.append({
                "tool": "pick_item",
                "arguments": {
                    "item_id": items[0]["id"]
                }
            })

        return random.choice(actions)


class RandomLLMClient(DummyLLMClient):
    pass


class OpenAIStubClient(DummyLLMClient):
    def choose_action(self, state, game_map):
        logger.warning(
            "OpenAI provider not implemented yet. Falling back to dummy behavior."
        )
        return super().choose_action(state, game_map)


def create_llm_client(provider: str):
    provider = provider.lower()

    if provider == "dummy":
        return DummyLLMClient()

    if provider == "random":
        return RandomLLMClient()

    if provider == "openai":
        return OpenAIStubClient()

    logger.warning(
        f"Unknown provider '{provider}', falling back to dummy."
    )

    return DummyLLMClient()