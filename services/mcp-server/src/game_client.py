import os
import httpx
from typing import Any, Dict

GAME_SERVICE_URL = os.getenv("GAME_SERVICE_URL", "http://game-service:8000")


class GameClient:
    def __init__(self, base_url: str = GAME_SERVICE_URL):
        self.base_url = base_url
        self.client = httpx.AsyncClient(timeout=5.0)

    async def close(self):
        await self.client.aclose()

    async def _get(self, path: str) -> Dict[str, Any]:
        response = await self.client.get(f"{self.base_url}{path}")
        response.raise_for_status()
        return response.json()

    async def _post(self, path: str, data: Dict[str, Any]) -> Dict[str, Any]:
        response = await self.client.post(f"{self.base_url}{path}", json=data)
        response.raise_for_status()
        return response.json()

    async def get_player_state(self) -> Dict[str, Any]:
        return await self._get("/player")

    async def move_player(self, direction: str) -> Dict[str, Any]:
        return await self._post("/move", {"direction": direction})

    async def attack_mob(self, mob_id: int) -> Dict[str, Any]:
        return await self._post("/attack", {"mob_id": mob_id})

    async def pick_item(self, item_id: int) -> Dict[str, Any]:
        return await self._post("/pick", {"item_id": item_id})

    async def get_map(self) -> Dict[str, Any]:
        return await self._get("/map")