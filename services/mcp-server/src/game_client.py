import os
import httpx
from typing import Any, Dict, Optional

GAME_SERVICE_URL = os.getenv("GAME_SERVICE_URL", "http://game-service:8000")

class GameClient:
    def __init__(self, base_url: str = GAME_SERVICE_URL):
        self.base_url = base_url
        self.client = httpx.AsyncClient(timeout=10.0)

    async def close(self):
        await self.client.aclose()

    async def _get(self, path: str) -> Dict[str, Any]:
        response = await self.client.get(f"{self.base_url}{path}")
        response.raise_for_status()
        return response.json()

    async def _post(self, path: str, data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        response = await self.client.post(f"{self.base_url}{path}", json=data)
        if response.status_code == 400:
            return {"error": response.json().get("detail", "Unknown game error")}
        response.raise_for_status()
        return response.json()


    async def get_state(self) -> Dict[str, Any]:
        return await self._get("/state")

    async def move_player(self, direction: str) -> Dict[str, Any]:
        return await self._post("/move", {"direction": direction})

    async def attack_mob(self, mob_id: int) -> Dict[str, Any]:
        return await self._post("/attack", {"mob_id": mob_id})

    async def pick_item(self, item_id: int) -> Dict[str, Any]:
        return await self._post("/pick", {"item_id": item_id})

    async def defend(self) -> Dict[str, Any]:
        return await self._post("/action/defend")

    async def skip_turn(self) -> Dict[str, Any]:
        return await self._post("/action/skip_turn")

    async def use_skill(self, skill_id: int, target_x: int, target_y: int) -> Dict[str, Any]:
        return await self._post("/action/use_skill", {
            "skill_id": skill_id, "target_x": target_x, "target_y": target_y
        })

    async def use_item(self, item_id: int) -> Dict[str, Any]:
        return await self._post("/action/use_item", {"item_id": item_id})
    
    async def end_turn(self) -> Dict[str, Any]:
        return await self._post("/end_turn")
    
    async def reset_game(self) -> Dict[str, Any]:
        return await self._post("/reset", data={})