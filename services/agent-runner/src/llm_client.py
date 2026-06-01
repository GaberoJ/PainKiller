import random
import logging
import json
import requests
import os
from abc import ABC, abstractmethod
from typing import Literal, Optional
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

class GameAction(BaseModel):
    action: Literal["move_player", "attack_mob", "use_skill", "use_item", "defend", "skip_turn"] = Field(
        description="The tactical action you want to take this turn."
    )
    direction: Optional[Literal["up", "down", "left", "right"]] = Field(
        default=None, description="Required if action is 'move_player'"
    )
    mob_id: Optional[int] = Field(
        default=None, description="Required if action is 'attack_mob'"
    )
    skill_id: Optional[int] = Field(
        default=None, description="Required if action is 'use_skill'"
    )
    target_x: Optional[int] = Field(
        default=None, description="X coordinate for 'use_skill' (-1 if no target)"
    )
    target_y: Optional[int] = Field(
        default=None, description="Y coordinate for 'use_skill' (-1 if no target)"
    )
    item_id: Optional[int] = Field(
        default=None, description="Required if action is 'use_item'"
    )


class LLMProvider(ABC):
    """Abstract base class for LLM providers"""
    
    @abstractmethod
    def call(self, prompt: str, max_tokens: int = 500) -> str:
        """Call LLM and return text response"""
        pass


class DummyProvider(LLMProvider):
    """
    Dummy provider for testing.
    Returns random action without real LLM call.
    """
    
    def __init__(self):
        self.name = "Dummy"
    
    def call(self, prompt: str, max_tokens: int = 500) -> dict:
        """Return random action"""
        actions = [
            {"action": "move_player", "direction": "up"},
            {"action": "move_player", "direction": "down"},
            {"action": "move_player", "direction": "left"},
            {"action": "move_player", "direction": "right"},
            {"action": "defend"},
            {"action": "skip_turn"}
        ]
        
        action = random.choice(actions)
        logger.debug(f"Dummy action: {action}")
        return action


class OpenAIProvider(LLMProvider):
    """
    OpenAI provider (GPT-3.5 or GPT-4)
    """
    
    def __init__(self, api_key: str = None, model: str = "gpt-3.5-turbo"):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.model = model or os.getenv("LLM_MODEL", "gpt-3.5-turbo")
        self.name = f"OpenAI ({self.model})"
        
        if not self.api_key:
            raise ValueError("OPENAI_API_KEY not set")
        
        try:
            import openai
            self.openai_client = openai.OpenAI(api_key=self.api_key)
        except ImportError:
            raise ImportError("openai package required for OpenAI provider")
    
    def call(self, prompt: str, max_tokens: int = 500) -> dict:
        """Call OpenAI API with Constrained Decoding (Structured Outputs)"""
        try:
            response = self.openai_client.beta.chat.completions.parse(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an elite AI player in a tough roguelike dungeon. Analyze the state and return the single best action."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                response_format=GameAction,
                max_tokens=max_tokens,
                temperature=0.1  # ??
            )

            parsed_message = response.choices[0].message.parsed
            if not parsed_message:
                raise ValueError("Failed to parse response into GameAction schema")
                
            logger.debug(f"OpenAI response: {parsed_message}")
            
            return parsed_message.model_dump(exclude_none=True)
        
        except Exception as e:
            logger.error(f"OpenAI Structured Output error: {e}")
            raise


class YandexGPTProvider(LLMProvider):
    """
    YandexGPT provider
    """
    
    def __init__(self, folder_id: str = None, api_key: str = None, model: str = "yandexgpt"):
        self.folder_id = folder_id or os.getenv("YANDEX_FOLDER_ID")
        self.api_key = api_key or os.getenv("YANDEX_API_KEY")
        self.model = model 
        self.name = f"YandexGPT ({self.model})"
        
        if not self.folder_id or not self.api_key:
            logger.warning("YandexGPTProvider initialized without credentials. API calls will fail.")
    
    def call(self, prompt: str, max_tokens: int = 500) -> dict:
        if not self.folder_id or not self.api_key:
            raise ValueError("Yandex Cloud credentials missing")

        url = "https://llm.api.cloud.yandex.net/foundationModels/v1/completion"
        
        headers = {
            "Authorization": f"Api-Key {self.api_key}",
            "x-folder-id": self.folder_id,
            "Content-Type": "application/json"
        }
        
        data = {
            "modelUri": f"gpt://{self.folder_id}/{self.model}",
            "completionOptions": {
                "stream": False,
                "temperature": 0.1,  # ??
                "maxTokens": max_tokens
            },
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are an elite AI player in a roguelike dungeon. Analyze the state. "
                        "You must respond ONLY with a valid JSON object matching the schema. "
                        "Do not include markdown formatting like ```json ... ```."
                    )
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "responseFormat": {"type": "json_object"} 
        }

        try:
            response = requests.post(url, headers=headers, json=data, timeout=15)
            response.raise_for_status()
            
            result = response.json()
            text_response = result["result"]["alternatives"][0]["message"]["text"].strip()
            
            raw_json = json.loads(text_response)

            validated_action = GameAction(**raw_json)

            return validated_action.model_dump(exclude_none=True)

        except requests.exceptions.RequestException as req_err:
            logger.error(f"YandexGPT Network/API error: {req_err}")
            raise RuntimeWarning(f"YandexGPT unavailable: {req_err}")
            
        except (json.JSONDecodeError, TypeError, ValueError) as parse_err:
            logger.error(f"YandexGPT output validation failed: {parse_err}. Raw text: {text_response if 'text_response' in locals() else 'None'}")
            raise ValueError(f"YandexGPT broke the contract: {parse_err}")


class FakeLLM(LLMProvider):
    """Fake LLM for unit tests (no real API calls)"""
    
    def __init__(self, action_sequence: list):
        """
        action_sequence: list of actions to return
        
        Example:
        FakeLLM([
            {"action": "move_player", "direction": "up"},
            {"action": "defend"}
        ])
        """
        self.action_sequence = action_sequence
        self.call_count = 0
        self.name = "FakeLLM"
    
    def call(self, prompt: str, max_tokens: int = 500) -> dict:
        """Return next action from sequence"""
        action = self.action_sequence[self.call_count % len(self.action_sequence)]
        self.call_count += 1
        
        return action


def get_llm_provider(provider_name: str, **kwargs) -> LLMProvider:
    """Get LLM provider by name"""
    
    provider_name = provider_name.lower()
    
    if provider_name == "dummy":
        return DummyProvider()
    
    elif provider_name == "openai":
        return OpenAIProvider(
            api_key=kwargs.get("openai_api_key"),
            model=kwargs.get("llm_model")
        )
    
    elif provider_name == "yandex":
        return YandexGPTProvider(
            folder_id=kwargs.get("yandex_folder_id"),
            api_key=kwargs.get("yandex_api_key"),
            model=kwargs.get("llm_model", "yandexgpt")
        )
    
    else:
        raise ValueError(f"Unknown LLM provider: {provider_name}")


def create_llm_client(provider: str):
    """Legacy function for backward compatibility"""
    return get_llm_provider(provider)