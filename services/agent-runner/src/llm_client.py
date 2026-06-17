import random
import logging
import json
from abc import ABC, abstractmethod
from typing import Any, Dict, Type
from pydantic import BaseModel, ValidationError
from src.game_action import GameAction, MobAction, get_mob_functions, get_player_functions

logger = logging.getLogger(__name__)


class LLMProvider(ABC):
    """Abstract base class for LLM providers"""
    def __init__(self, response_model: Type[BaseModel] = GameAction):
        self.response_model = response_model
        player_prompt = (
            "You are a tactical roguelike player.\n"
            "Goal order: survive > defeat enemies > use strong skills effectively > preserve resources.\n"
            "After all enemies are defeated, immediately travel to the exit to enter the next level.\n"
            "\n"
            "Decision rules:\n"
            "Evaluate ready skills before basic attacks and before movement.\n"
            "If a READY skill can hit an enemy, kill an enemy, hit multiple enemies, or create a strong tactical advantage, "
            "prefer use_skill over attack_mob and over move_player.\n"
            "If no skill is clearly valuable, then prefer attack_mob when an enemy is adjacent.\n"
            "Move if it improves position, closes distance, escapes danger, or enables a better future action.\n"
            "Do not move if a strong skill can solve the turn without movement.\n"
            "Use an item only when it has immediate tactical value.\n"
            "Defend only if threatened and no better proactive action exists.\n"
            "Skip turn only as a last resort.\n"
        )
        mob_prompt = (
            "You are a tactical roguelike mob controlled by an LLM.\n"
            "Goal order: survive > attack the player > create tactical pressure > protect allies > move only when useful.\n"
            "\n"
            "Decision rules:\n"
            "Prefer attack when the player is adjacent.\n"
            "Prefer empower when it creates a strong advantage for a nearby ally or self.\n"
            "Prefer heal when survival is threatened or an important ally is injured.\n"
            "Move only when attack is impossible or movement improves tactical position.\n"
            "Do not move randomly.\n"
            "If the player can already be attacked, do not move instead.\n"
        )
        self.system_prompt = (
            player_prompt if response_model == GameAction else mob_prompt
            + "Always verify that the chosen action can actually be executed.\n"
            + "Never repeat a recently failed action if another reasonable action exists.\n"
            + "Do not oscillate between the same cells.\n"
            + "If a plan is not working, try a different approach.\n"
        )
    
    @abstractmethod
    def call(self, state: Dict[str, Any], max_tokens: int = 500) -> dict:
        """Call LLM with structured game state and return validated action dict."""
        pass


class DummyProvider(LLMProvider):
    """
    Dummy provider for testing.
    Returns random action without real LLM call.
    """

    def __init__(self, response_model: Type[BaseModel] = GameAction):
        super().__init__(response_model=response_model)
        self.name = "Dummy"
    
    def call(self, state: Dict[str, Any], max_tokens: int = 500) -> dict:
        """Return random action"""
        if self.response_model is MobAction:
            actions = [
                {"action": "attack"},
                {"action": "move", "new_position": (random.randint(0, 9), random.randint(0, 9))},
                {"action": "heal", "target_mob_id": 1},
                {"action": "empower", "target_mob_id": 1},
            ]
        else:
            actions = [
                {"action": "move_player", "direction": "up"},
                {"action": "move_player", "direction": "down"},
                {"action": "move_player", "direction": "left"},
                {"action": "move_player", "direction": "right"},
                {"action": "defend"},
                {"action": "skip_turn"},
            ]

        action = random.choice(actions)
        logger.debug(f"Dummy action: {action}")
        return action


class OpenAIProvider(LLMProvider):
    """
    OpenAI provider with constrained decoding / structured validation.
    """

    def __init__(
        self,
        api_key: str = None,
        model: str = "gpt-3.5-turbo",
        base_url: str = None,
        response_model: Type[BaseModel] = GameAction,
    ):
        super().__init__(response_model=response_model)
        self.api_key = api_key
        self.model = model
        self.name = f"OpenAI ({self.model})"
        self.base_url = base_url

        if not self.api_key:
            raise ValueError("OPENAI_API_KEY not set")

        try:
            import openai
            self.openai_client = openai.OpenAI(api_key=self.api_key, base_url=self.base_url)
        except ImportError:
            raise ImportError("openai package required for OpenAI provider")

    def call(self, state: Dict[str, Any], max_tokens: int = 500) -> dict:
        """Call OpenAI API with compact structured state and validate output."""
        try:
            response = self.openai_client.beta.chat.completions.parse(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {
                        "role": "user",
                        "content": json.dumps(state, ensure_ascii=False, indent=2),
                    },
                ],
                response_format=self.response_model,
                max_tokens=max_tokens,
                temperature=0.1,
            )

            parsed_message = response.choices[0].message.parsed
            if not parsed_message:
                raise ValueError(f"Failed to parse response into {self.response_model.__name__} schema")
                
            logger.debug(f"OpenAI response: {parsed_message}")
            
            return parsed_message.model_dump(exclude_none=True)
        
        except Exception as e:
            logger.error(f"OpenAI Structured Output error: {e}")
            raise


class GigaChatProvider(LLMProvider):
    """
    GigaChat provider
    """

    def __init__(
        self,
        credentials: str = None,
        model: str = "GigaChat-2-Max",
        response_model: Type[BaseModel] = GameAction,
    ):
        super().__init__(response_model=response_model)
        self.credentials = credentials
        self.model = model
        self.name = f"GigaChat ({self.model})"

        if not self.credentials:
            raise ValueError("GIGACHAT_CREDENTIALS not set")

        try:
            from gigachat import GigaChat

            self.client = GigaChat(
                credentials=self.credentials,
                scope="GIGACHAT_API_PERS",
                model=self.model,
                verify_ssl_certs=False,
            )
        except ImportError:
            raise ImportError("gigachat package required for GigaChat provider")

    def call(self, state: Dict[str, Any], max_tokens: int = 500) -> dict:
        """
        Call GigaChat API with compact structured state and validate output.
        """
        try:
            from gigachat.models import Chat, Messages
            from gigachat.models.chat import ChatFunctionCall

            if self.response_model is MobAction:
                functions = get_mob_functions()
            else:
                functions = get_player_functions()

            messages = [
                Messages(role="system", content=self.system_prompt),
                Messages(role="user", content=json.dumps(state, ensure_ascii=False)),
            ]

            for attempt in range(2):
                response = self.client.chat(
                    Chat(
                        model=self.model,
                        messages=messages,
                        functions=functions,
                        function_call=ChatFunctionCall(name="game_action"),
                        temperature=0.1,
                        max_tokens=max_tokens,
                    )
                )

                message = response.choices[0].message
                args = message.function_call.arguments

                try:
                    validated = self.response_model.model_validate(args)

                    logger.debug(f"GigaChat validated: {validated}")

                    return validated.model_dump(exclude_none=True)

                except ValidationError as e:
                    if attempt == 1:
                        raise

                    logger.warning(f"Validation failed, retrying with error feedback: {e}")

                    messages = [
                            Messages(role="assistant", content="", function_call=message.function_call),
                            Messages(role="user", content=(
                                    "Your previous game_action was INVALID.\n"
                                    f"Validation error: {e}\n"
                                    "Return game_action again."
                                    " All required arguments must be present."
                                )),
                        ]

        except Exception as e:
            logger.error(f"GigaChat error: {e}")
            raise


class FakeLLM(LLMProvider):
    """Fake LLM for unit tests (no real API calls)"""

    def __init__(self, action_sequence: list, response_model: Type[BaseModel] = GameAction):
        super().__init__(response_model=response_model)
        self.action_sequence = action_sequence
        self.call_count = 0
        self.name = "FakeLLM"

    def call(self, state: Dict[str, Any], max_tokens: int = 500) -> dict:
        """Return next action from sequence"""
        if self.action_sequence:
            action = self.action_sequence[self.call_count % len(self.action_sequence)]
            self.call_count += 1
            return action

        return {"action": "skip_turn"}

def get_llm_provider(provider_name: str = "dummy", **kwargs) -> LLMProvider:
    """Get LLM provider by name"""

    is_mob = kwargs.get("is_mob")
    if is_mob:
        response_model = MobAction
    else:
        response_model = GameAction

    provider_name = provider_name.lower()
    if provider_name == "dummy":
        return DummyProvider(response_model=response_model)

    elif provider_name == "openai":
        return OpenAIProvider(
            api_key=kwargs.get("openai_api_key"),
            base_url=kwargs.get("openai_api_base"),
            model=kwargs.get("llm_model"),
            response_model=response_model,
        )
    
    elif provider_name == "gigachat":
        return GigaChatProvider(
            credentials=kwargs.get("gigachat_credentials"),
            model=kwargs.get("llm_model", "GigaChat-2-Max"),
            response_model=response_model,
        )
    
    else:
        raise ValueError(f"Unknown LLM provider: {provider_name}")
